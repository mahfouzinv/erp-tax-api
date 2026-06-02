import requests
import json
from datetime import datetime
from models import db, Invoice

# --- إعدادات مصلحة الضرائب ---
CLIENT_ID = "41c0d4da-eac1-49c0-8f3b-f656b220ab22" # ⚠️ يُنصح مستقبلاً بنقلها لملف .env
CLIENT_SECRET = "00819f13-790b-48b8-8fc2-f01a7c686387"
TOKEN_URL = "https://id.eta.gov.eg/connect/token"
RECENT_DOCS_URL = "https://api.invoicing.eta.gov.eg/api/v1.0/documents/recent"

def get_eta_token():
    """الحصول على توكن المصادقة من مصلحة الضرائب"""
    payload = {
        'grant_type': 'client_credentials',
        'client_id': CLIENT_ID,
        'client_secret': CLIENT_SECRET,
        'scope': 'InvoicingAPI'
    }
    headers = {'Content-Type': 'application/x-www-form-urlencoded'}
    try:
        response = requests.post(TOKEN_URL, data=payload, headers=headers)
        response.raise_for_status()
        return response.json().get('access_token')
    except Exception as e:
        print(f"❌ خطأ في الحصول على التوكن: {e}")
        return None

def fetch_recent_invoices(token, date_from=None, date_to=None):
    """جلب قائمة الفواتير بجميع صفحاتها مع دعم فلتر التاريخ"""
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json'
    }
    
    all_invoices = []
    page_no = 1
    page_size = 100 

    if date_from and date_to:
        print(f"جاري سحب الفواتير من {date_from} إلى {date_to}...")
    else:
        print("جاري سحب أحدث الفواتير من المنظومة...")

    while True:
        params = {
            'pageSize': str(page_size),
            'pageNo': str(page_no)
        }
        
        if date_from and date_to:
            params['issueDateFrom'] = f"{date_from}T00:00:00Z"
            params['issueDateTo'] = f"{date_to}T23:59:59Z"

        try:
            response = requests.get(RECENT_DOCS_URL, headers=headers, params=params)
            response.raise_for_status()
            
            data = response.json()
            result = data.get('result', [])
            
            if not result:
                break
                
            all_invoices.extend(result)
            print(f"تم سحب الصفحة رقم {page_no} (تحتوي على {len(result)} فاتورة)...")
            
            if len(result) < page_size:
                break
                
            page_no += 1
            
        except Exception as e:
            print(f"❌ خطأ أثناء جلب الفواتير في الصفحة {page_no}: {e}")
            break

    print(f"✅ إجمالي الفواتير التي تم سحبها: {len(all_invoices)}")
    return all_invoices

def save_to_db(invoices, token, tenant_id):
    """استخراج التفاصيل وحفظها مباشرة في قاعدة بيانات PostgreSQL"""
    if not invoices:
        print("⚠ لا توجد فواتير لتصديرها.")
        return 0

    new_invoices_count = 0
    
    for doc in invoices:
        uuid = doc.get('uuid', '')
        if not uuid:
            continue
            
        # التحقق مما إذا كانت الفاتورة موجودة بالفعل في قاعدة البيانات لتفادي التكرار
        existing_invoice = Invoice.query.filter_by(uuid=uuid).first()
        if existing_invoice:
            continue
            
        print(f"جاري سحب بيانات الفاتورة وحفظها في قاعدة البيانات: {uuid}")
        
        url_full = f"https://api.invoicing.eta.gov.eg/api/v1.0/documents/{uuid}/details"
        headers_full = {'Authorization': f'Bearer {token}', 'Accept': 'application/json'}
        full_doc = {}
        try:
            res = requests.get(url_full, headers=headers_full)
            if res.status_code == 200:
                data = res.json()
                if 'document' in data:
                    if isinstance(data['document'], str):
                        full_doc = json.loads(data['document'])
                    else:
                        full_doc = data['document']
                else:
                    full_doc = data
        except Exception as e:
            pass

        # استخراج البيانات
        doc_type = full_doc.get('documentType') or doc.get('typeName', '')
        status = doc.get('status', '')
        
        date_issued_str = full_doc.get('dateTimeIssued') or doc.get('dateTimeIssued', '')
        date_issued_str = date_issued_str.replace('T', ' ').replace('Z', '')
        # تحويل النص إلى تاريخ إذا لزم الأمر لقاعدة البيانات
        try:
            issue_date = datetime.strptime(date_issued_str, "%Y-%m-%d %H:%M:%S")
        except:
            issue_date = None
        
        total_sales = full_doc.get('totalSalesAmount') or doc.get('totalSalesAmount') or doc.get('totalSales', 0.0)
        total_amount = full_doc.get('totalAmount') or doc.get('totalAmount') or doc.get('total', 0.0)
        
        vat = 0.0
        wht = 0.0
        tax_totals = full_doc.get('taxTotals') or doc.get('taxTotals', [])
        for tax in tax_totals:
            if tax.get('taxType') == 'T1':
                vat += float(tax.get('amount', 0))
            elif tax.get('taxType') == 'T4':
                wht += float(tax.get('amount', 0))
                
        # بيانات البائع والمشتري
        issuer = full_doc.get('issuer', {})
        seller_name = issuer.get('name') or doc.get('issuerName', '')
        seller_id = issuer.get('id') or doc.get('issuerId', '')
        
        receiver = full_doc.get('receiver', {})
        buyer_name = receiver.get('name') or doc.get('receiverName', '')
        buyer_id = receiver.get('id') or doc.get('receiverId', '')

        # إنشاء سجل (Record) جديد
        new_invoice = Invoice(
            tenant_id=tenant_id,
            uuid=uuid,
            document_type=doc_type,
            status=status,
            issue_date=issue_date,
            total_amount=float(total_amount),
            total_sales=float(total_sales),
            vat_amount=vat,
            wht_amount=wht,
            seller_name=seller_name,
            seller_id=seller_id,
            buyer_name=buyer_name,
            buyer_id=buyer_id
        )
        
        # إضافة السجل إلى الجلسة
        db.session.add(new_invoice)
        new_invoices_count += 1

    # الحفظ النهائي لكل الفواتير الجديدة في قاعدة البيانات دفعة واحدة
    if new_invoices_count > 0:
        db.session.commit()
        print(f"✅ تم إضافة ({new_invoices_count}) فواتير جديدة بنجاح إلى قاعدة البيانات!")
    else:
        print("⚠ جميع الفواتير الواردة مسجلة بالفعل في قاعدة البيانات.")
        
    return new_invoices_count