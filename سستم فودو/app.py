import os
import sqlite3
from flask import Flask, jsonify, request
from flask_cors import CORS
from datetime import datetime

app = Flask(__name__)
CORS(app)

DB_NAME = "voodoo_pos.db"

def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # جدول المبيعات الرئيسي
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            total_price REAL NOT NULL,
            order_time TEXT NOT NULL
        )
    ''')
    
    # جدول تفاصيل الأصناف جوه كل أوردر
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            item_name TEXT NOT NULL,
            price REAL NOT NULL,
            qty INTEGER NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders (id)
        )
    ''')
    conn.commit()
    conn.close()

# إنشاء قاعدة البيانات والجداول فوراً عند بدء السيرفر
init_db()

@app.route('/api/cashier/save-order', methods=['POST'])
def save_order():
    try:
        data = request.json
        if not data or 'items' not in data:
            return jsonify({"status": "error", "message": "بيانات الطلب غير مكتملة"}), 400
        
        total_price = float(data.get("total_price", 0))
        current_time = datetime.now().strftime("%Y-%m-%d %I:%M:%S %p")
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # حفظ الأوردر الرئيسي في قاعدة البيانات
        cursor.execute("INSERT INTO orders (total_price, order_time) VALUES (?, ?)", (total_price, current_time))
        order_id = cursor.lastrowid
        
        # حفظ كل صنف جوه الأوردر وتكراره
        for item in data['items']:
            cursor.execute('''
                INSERT INTO order_items (order_id, item_name, price, qty)
                VALUES (?, ?, ?, ?)
            ''', (order_id, item['name'], float(item['price']), int(item['qty'])))
            
        conn.commit()
        conn.close()
        
        return jsonify({"status": "success", "order_id": order_id, "time": current_time}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/cashier/stats', methods=['GET'])
def get_stats():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # حساب إجمالي المبيعات وعدد الأوردرات حقيقي من الداتابيز
        row_stats = cursor.execute("SELECT COUNT(id) as count, SUM(total_price) as total FROM orders").fetchone()
        orders_count = row_stats['count'] or 0
        total_sales = row_stats['total'] or 0
        
        # جلب آخر 10 أوردرات عشان تظهر في السيستم
        orders_rows = cursor.execute("SELECT * FROM orders ORDER BY id DESC LIMIT 10").fetchall()
        
        recent_orders = []
        for order in orders_rows:
            items_rows = cursor.execute("SELECT item_name, price, qty FROM order_items WHERE order_id = ?", (order['id'],)).fetchall()
            items = [{"name": item['item_name'], "price": item['price'], "qty": item['qty']} for item in items_rows]
            
            recent_orders.append({
                "id": order['id'],
                "total_price": order['total_price'],
                "time": order['order_time'],
                "items": items
            })
            
        conn.close()
        return jsonify({
            "orders_count": orders_count,
            "total_sales": total_sales,
            "recent_orders": recent_orders
        }), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

if __name__ == '__main__':
    # تعديل الـ Port الديناميكي عشان ريندر يقدر يقراه أونلاين ويرفع السيرفر بنجاح
    port = int(os.environ.get("PORT", 5000))
    app.run(debug=False, host='0.0.0.0', port=port)