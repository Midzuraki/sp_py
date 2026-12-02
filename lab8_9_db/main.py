import os
import sqlite3
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = BASE_DIR / "src" / "shop_db"
DB_PATH = BASE_DIR / "data" / "shop_db.db"


def run_script(script_name):
    script_path = SCRIPTS_DIR / script_name
    if not script_path.exists():
        print(f"[-] Ошибка: Файл {script_name} не найден по пути {script_path}")
        return

    print(f"\n[>] Запуск {script_name}...\n" + "-" * 40)
    try:
        subprocess.run([sys.executable, str(script_path)], check=True)
    except subprocess.CalledProcessError:
        print(f"[-] Скрипт {script_name} завершился с ошибкой.")
    print("-" * 40)


def print_table(title, headers, rows):
    if not rows:
        print(f"\n--- Таблица {title} пуста ---")
        return

    print(f"\n--- Содержимое таблицы: {title} ---")

    widths = [len(str(h)) for h in headers]
    for row in rows:
        for i, val in enumerate(row):
            widths[i] = max(widths[i], len(str(val)))

    format_str = " | ".join([f"{{:<{w}}}" for w in widths])
    border = "-+-".join(["-" * w for w in widths])

    print(format_str.format(*headers))
    print(border)
    for row in rows:
        print(format_str.format(*[str(item) for item in row]))
    print(f"Всего записей: {len(rows)}")


def view_database():
    if not DB_PATH.exists():
        print(
            f"[-] База данных не найдена по пути: {DB_PATH}. Сначала инициализируйте её (Пункт 1)."
        )
        return

    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';"
        )
        tables = [row[0] for row in cursor.fetchall()]

        if not tables:
            print("[!] В базе данных пока нет таблиц.")
            return

        for table in tables:
            cursor.execute(f"PRAGMA table_info({table});")
            headers = [col[1] for col in cursor.fetchall()]

            cursor.execute(f"SELECT * FROM {table};")
            rows = cursor.fetchall()

            print_table(table, headers, rows)

        conn.close()
    except sqlite3.Error as e:
        print(f"[-] Ошибка при чтении БД: {e}")


def main_menu():
    while True:
        print("\n" + "=" * 50)
        print(" СИСТЕМА УПРАВЛЕНИЯ ЛАБОРАТОРНЫМИ РАБОТАМИ (SHOP_DB)")
        print("=" * 50)
        print("1. Инициализировать БД (init_db.py)")
        print("2. Заполнить БД тестовыми данными (seed_data.py)")
        print("3. Проверить структуру БД (check_db.py)")
        print("4. Проверить целостность связей (check_integrity.py)")
        print("5. Запустить демонстрацию CRUD (demo_crud.py)")
        print("6. Запустить тест SQL-инъекций (test_injection.py)")
        print("-" * 50)
        print("7. [ПРОСМОТР] Быстрый вывод всех таблиц БД в консоль")
        print("0. Выход")
        print("=" * 50)

        choice = input("Выберите действие (0-7): ").strip()

        if choice == "1":
            run_script("init_db.py")
        elif choice == "2":
            run_script("seed_data.py")
        elif choice == "3":
            run_script("check_db.py")
        elif choice == "4":
            run_script("check_integrity.py")
        elif choice == "5":
            run_script("demo_crud.py")
        elif choice == "6":
            run_script("test_injection.py")
        elif choice == "7":
            view_database()
        elif choice == "0":
            print("\nДо свидания!")
            break
        else:
            print("\n[-] Некорректный ввод. Пожалуйста, введите цифру от 0 до 7.")

        input("\nНажмите Enter, чтобы вернуться в меню...")


if __name__ == "__main__":
    try:
        main_menu()
    except KeyboardInterrupt:
        print("\n\nПрограмма принудительно завершена.")