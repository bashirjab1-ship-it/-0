import sqlite3

with sqlite3.connect('/storage/emulated/0/Bas/costoms.db') as conn:
    cursor = conn.cursor()

    # استعلام للتحقق من تكرار id
    sql_query = """
    SELECT id, COUNT(*) as count
    FROM users
    GROUP BY id
    HAVING COUNT(*) > 1
    """
    
    cursor.execute(sql_query)

    # طباعة النتائج
    duplicates = cursor.fetchall()
    if duplicates:
        print("القيم المكررة لـ ID:")
        for row in duplicates:
            print(f"ID: {row[0]}, عدد التكرارات: {row[1]}")
    else:
        print("لا توجد قيم مكررة لـ ID.")
