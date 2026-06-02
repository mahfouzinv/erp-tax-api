from flask import Flask, request, jsonify
from models import db, Invoice
from eta_sync import get_eta_token, fetch_recent_invoices, save_to_db

app = Flask(__name__)

# --- إعدادات قاعدة البيانات ---
# تم وضع كلمة المرور الافتراضية بنجاح
# ⚠️ يتبقى لك فقط استبدال [عنوان_السيرفر_الخاص_بك] بالجزء المتبقي من الرابط الذي ظهر لك في Supabase
app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://postgres:Moh@6515716@db.qynsxhlaaiczjghqtlok.supabase.co:5432/postgrestgres'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# تهيئة قاعدة البيانات وربطها بتطبيق Flask
db.init_app(app)

# إنشاء الجداول تلقائياً داخل قاعدة البيانات عند إقلاع السيرفر
with app.app_context():
    db.create_all()

@app.route('/', methods=['GET'])
def home():
    return "✅ سيرفر واجهة الضرائب (API) يعمل بنجاح ومربوط بنظام قاعدة البيانات العلائقية!"

@app.route('/api/sync-invoices', methods=['POST'])
def sync_invoices_api():
    """نقطة النهاية لاستقبال طلبات تحديث فواتير شركة معينة"""
    data = request.json or {}
    date_from = data.get('date_from', '')
    date_to = data.get('date_to', '')
    tenant_id = data.get('tenant_id', '') 

    # شرط إجباري لضمان حماية الفواتير داخل مساحة عمل محددة
    if not tenant_id:
        return jsonify({
            "status": "error", 
            "message": "خطأ معماري: يجب إرسال 'tenant_id' لضمان حفظ الفواتير في المساحة المعزولة للشركة الصحيحة."
        }), 400
    
    # الحصول على التوكن
    token = get_eta_token()
    if not token:
        return jsonify({"status": "error", "message": "فشل الاتصال بخوادم مصلحة الضرائب لطلب التوكن."}), 500
        
    # جلب الفواتير من المنظومة
    invoices = fetch_recent_invoices(token, date_from, date_to)
    
    if not invoices:
        return jsonify({"status": "success", "message": "لا توجد فواتير مسجلة في هذه الفترة الزمنية.", "newly_added": 0}), 200
        
    # حفظ الفواتير المستخرجة داخل قاعدة البيانات
    added_count = save_to_db(invoices, token, tenant_id)
    
    return jsonify({
        "status": "success",
        "message": "تمت عملية الفحص والمزامنة مع قاعدة البيانات بنجاح.",
        "total_fetched": len(invoices),
        "newly_added": added_count
    }), 200

if __name__ == '__main__':
    app.run(port=5000, debug=True)