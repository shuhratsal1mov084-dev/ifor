"""
Admin panel — alohida ishga tushiring: python admin_panel.py
Kategoriya va taom qo'shish/o'chirish uchun
"""
import database as db

def main():
    db.init_db()
    while True:
        print("\n" + "="*40)
        print("  ADMIN PANEL — MENYU BOSHQARUVI")
        print("="*40)
        print("1. Kategoriya qo'shish")
        print("2. Kategoriyalarni ko'rish / o'chirish")
        print("3. Taom qo'shish")
        print("4. Taomlarni ko'rish / o'chirish / yashirish")
        print("5. Zakazlarni ko'rish")
        print("0. Chiqish")
        choice = input("Tanlov: ").strip()

        if choice == "1":
            name = input("Kategoriya nomi: ").strip()
            emoji = input("Emoji (bo'sh qoldirsa 🍽): ").strip() or "🍽"
            db.add_category(name, emoji)
            print(f"✅ '{name}' kategoriyasi qo'shildi")

        elif choice == "2":
            cats = db.get_categories()
            if not cats:
                print("Kategoriya yo'q")
                continue
            for c in cats:
                print(f"  [{c['id']}] {c['emoji']} {c['name']}")
            del_id = input("O'chirish uchun ID (bo'sh — orqaga): ").strip()
            if del_id:
                db.delete_category(int(del_id))
                print("✅ O'chirildi (ichidagi taomlar ham)")

        elif choice == "3":
            cats = db.get_categories()
            if not cats:
                print("Avval kategoriya qo'shing!")
                continue
            for c in cats:
                print(f"  [{c['id']}] {c['emoji']} {c['name']}")
            cat_id = int(input("Kategoriya ID: ").strip())
            name = input("Taom nomi: ").strip()
            desc = input("Tavsif (bo'sh qoldirsa o'tkazib yuboradi): ").strip()
            price = int(input("Narx (so'm): ").strip())
            db.add_menu_item(cat_id, name, desc or None, price)
            print(f"✅ '{name}' qo'shildi — {price:,} so'm")

        elif choice == "4":
            items = db.get_all_items()
            if not items:
                print("Taom yo'q")
                continue
            for item in items:
                status = "✅" if item['available'] else "🚫"
                print(f"  [{item['id']}] {status} {item['name']} — {item['price']:,} so'm")
            print("\na - yashirish/ko'rsatish, d - o'chirish, bo'sh - orqaga")
            action = input("Harakat: ").strip()
            if action in ("a", "d"):
                item_id = int(input("Taom ID: ").strip())
                if action == "a":
                    db.toggle_item(item_id)
                    print("✅ Holat o'zgartirildi")
                else:
                    db.delete_item(item_id)
                    print("✅ O'chirildi")

        elif choice == "5":
            orders = db.get_orders()
            if not orders:
                print("Zakaz yo'q")
                continue
            for o in orders:
                print(f"\n#{o['id']} | {o['status'].upper()} | {o['created_at'][:16]}")
                print(f"  👤 {o['user_name']} | 📱 {o['phone']}")
                print(f"  💰 {o['total_price']:,} so'm")

        elif choice == "0":
            print("Chiqildi.")
            break

if __name__ == "__main__":
    main()