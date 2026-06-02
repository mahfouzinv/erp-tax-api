from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class Invoice(db.Model):
    __tablename__ = 'invoices'
    
    id = db.Column(db.Integer, primary_key=True)
    # حقل أساسي لتمييز كل شركة في نظام الـ SaaS
    tenant_id = db.Column(db.String(50), nullable=False, index=True) 
    # الرقم الإلكتروني الفريد (لمنع تكرار نفس الفاتورة)
    uuid = db.Column(db.String(100), unique=True, nullable=False) 
    
    document_type = db.Column(db.String(50))
    status = db.Column(db.String(20))
    issue_date = db.Column(db.DateTime)
    
    total_amount = db.Column(db.Float, default=0.0)
    total_sales = db.Column(db.Float, default=0.0)
    vat_amount = db.Column(db.Float, default=0.0) # ضريبة القيمة المضافة
    wht_amount = db.Column(db.Float, default=0.0) # الخصم تحت حساب الضريبة
    
    seller_name = db.Column(db.String(255))
    seller_id = db.Column(db.String(50))
    buyer_name = db.Column(db.String(255))
    buyer_id = db.Column(db.String(50))