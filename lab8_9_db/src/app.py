import tkinter as tk
from tkinter import messagebox, ttk

from shop_db.config import DEFAULT_DB_PATH
from shop_db.crud import (
    add_product,
    add_supplier,
    delete_record,
    get_all,
    get_by_id,
    search_child_by_keyword,
    update_record,
)

PARENT = "suppliers"
CHILD = "products"

PARENT_COLUMNS = (
    ("id", "ID", 50),
    ("name", "Название", 190),
    ("manager", "Менеджер", 130),
    ("phone", "Телефон", 120),
)
CHILD_COLUMNS = (
    ("id", "ID", 50),
    ("name", "Наименование", 200),
    ("quantity", "Кол-во", 70),
    ("price", "Цена", 80),
    ("supplier_id", "ID поставщика", 100),
)

SUPPLIER_FIELDS = (
    ("name", "Название *"),
    ("manager", "Менеджер"),
    ("phone", "Телефон"),
)
PRODUCT_FIELDS = (
    ("name", "Наименование *"),
    ("quantity", "Количество *"),
    ("price", "Цена *"),
    ("supplier_id", "ID поставщика *"),
)


def _required(text: str, label: str) -> str:
    value = text.strip()
    if not value:
        raise ValueError(f"Ошибка ввода: поле «{label}» не может быть пустым")
    return value


def _to_int(text: str, label: str, minimum=None) -> int:
    try:
        number = int(text.strip())
    except ValueError:
        raise ValueError(f"Ошибка ввода: «{label}» должно быть целым числом") from None
    if minimum is not None and number < minimum:
        raise ValueError(f"Ошибка ввода: «{label}» не может быть меньше {minimum}")
    return number


def _to_price(text: str) -> float:
    try:
        price = float(text.strip().replace(",", "."))
    except ValueError:
        raise ValueError("Ошибка ввода: «Цена» должна быть числом") from None
    if not 0 <= price < float("inf"):
        raise ValueError("Ошибка ввода: «Цена» должна быть неотрицательным числом")
    return price


def _cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


class ShopApp:
    def __init__(self, root: tk.Tk, db_path=DEFAULT_DB_PATH) -> None:
        self.root = root
        self.db_path = db_path
        self.search_var = tk.StringVar()
        self.status_var = tk.StringVar()
        self._form_vars = {}
        self._form_submit = None
        self._build_ui()
        try:
            self._refresh_all()
        except Exception as error:
            messagebox.showerror(
                "Ошибка базы данных",
                f"Не удалось прочитать БД: {error}\n\n"
                "Создайте её командами:\n"
                "python -m shop_db.init_db\npython -m shop_db.seed_data",
            )

    def _build_ui(self) -> None:
        root = self.root
        root.title("Магазин: поставщики и товары")
        root.geometry("1050x560")
        root.minsize(820, 420)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)

        toolbar = ttk.Frame(root, padding=(8, 8, 8, 0))
        toolbar.grid(row=0, column=0, sticky="ew")
        ttk.Button(toolbar, text="Новый поставщик", command=self.on_add_parent).pack(
            side="left", padx=(0, 4)
        )
        ttk.Button(toolbar, text="Добавить товар", command=self.on_add_child).pack(
            side="left", padx=4
        )
        ttk.Separator(toolbar, orient="vertical").pack(side="left", fill="y", padx=10)
        ttk.Button(toolbar, text="Правка", command=self.on_edit_selected).pack(
            side="left", padx=4
        )
        ttk.Button(toolbar, text="Удалить", command=self.on_delete_selected).pack(
            side="left", padx=4
        )

        body = ttk.Frame(root, padding=8)
        body.grid(row=1, column=0, sticky="nsew")
        body.columnconfigure(0, weight=2)
        body.columnconfigure(1, weight=3)
        body.rowconfigure(0, weight=1)

        left = ttk.LabelFrame(body, text="Поставщики", padding=6)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.tree_parent = self._make_tree(left, PARENT_COLUMNS, row=0)

        right = ttk.LabelFrame(body, text="Товары", padding=6)
        right.grid(row=0, column=1, sticky="nsew")
        search_bar = ttk.Frame(right)
        search_bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        ttk.Label(search_bar, text="Поиск по названию:").pack(side="left")
        entry = ttk.Entry(search_bar, textvariable=self.search_var)
        entry.pack(side="left", fill="x", expand=True, padx=6)
        entry.bind("<Return>", lambda event: self.on_search())
        ttk.Button(search_bar, text="Искать", command=self.on_search).pack(side="left")
        ttk.Button(search_bar, text="Показать все", command=self.on_reset).pack(
            side="left", padx=(4, 0)
        )
        self.tree_child = self._make_tree(right, CHILD_COLUMNS, row=1)

        self.tree_parent.bind(
            "<<TreeviewSelect>>", lambda event: self._sync_selection(self.tree_parent, self.tree_child)
        )
        self.tree_child.bind(
            "<<TreeviewSelect>>", lambda event: self._sync_selection(self.tree_child, self.tree_parent)
        )

        ttk.Label(root, textvariable=self.status_var, anchor="w", padding=(10, 3)).grid(
            row=2, column=0, sticky="ew"
        )

    @staticmethod
    def _make_tree(parent, columns, row: int) -> ttk.Treeview:
        tree = ttk.Treeview(
            parent,
            columns=[name for name, _title, _width in columns],
            show="headings",
            selectmode="browse",
        )
        for name, title, width in columns:
            tree.heading(name, text=title)
            tree.column(name, width=width, anchor="w")
        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.grid(row=row, column=0, sticky="nsew")
        scrollbar.grid(row=row, column=1, sticky="ns")
        parent.rowconfigure(row, weight=1)
        parent.columnconfigure(0, weight=1)
        return tree

    @staticmethod
    def _sync_selection(active: ttk.Treeview, other: ttk.Treeview) -> None:
        if active.selection() and other.selection():
            other.selection_remove(other.selection())

    @staticmethod
    def _fill(tree: ttk.Treeview, rows) -> None:
        tree.delete(*tree.get_children())
        for row in rows:
            tree.insert("", "end", values=[_cell(value) for value in row])

    def _refresh_all(self) -> None:
        parents = get_all(self.db_path, PARENT)
        children = get_all(self.db_path, CHILD)
        self.search_var.set("")
        self._fill(self.tree_parent, parents)
        self._fill(self.tree_child, children)
        self.status_var.set(f"Поставщиков: {len(parents)}   Товаров: {len(children)}")

    def _selected(self):
        for table, tree in ((PARENT, self.tree_parent), (CHILD, self.tree_child)):
            selection = tree.selection()
            if selection:
                return table, int(tree.item(selection[0], "values")[0])
        return None, None

    def _open_form(self, title, fields, initial, on_ok) -> None:
        win = tk.Toplevel(self.root)
        win.title(title)
        win.resizable(False, False)
        win.transient(self.root)
        body = ttk.Frame(win, padding=12)
        body.grid(row=0, column=0, sticky="nsew")

        variables = {}
        first_entry = None
        for row, (key, label) in enumerate(fields):
            ttk.Label(body, text=label).grid(row=row, column=0, sticky="w", padx=(0, 8), pady=3)
            variable = tk.StringVar(value=initial.get(key, ""))
            entry = ttk.Entry(body, textvariable=variable, width=34)
            entry.grid(row=row, column=1, pady=3)
            variables[key] = variable
            if first_entry is None:
                first_entry = entry

        def submit() -> None:
            on_ok(win, {key: variable.get() for key, variable in variables.items()})

        buttons = ttk.Frame(body)
        buttons.grid(row=len(fields), column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(buttons, text="Сохранить", command=submit).pack(side="left", padx=4)
        ttk.Button(buttons, text="Отмена", command=win.destroy).pack(side="left")
        win.bind("<Return>", lambda event: submit())
        win.bind("<Escape>", lambda event: win.destroy())
        first_entry.focus_set()
        win.grab_set()
        self._form_vars = variables
        self._form_submit = submit

    def on_add_parent(self) -> None:
        try:
            self._open_form("Новый поставщик", SUPPLIER_FIELDS, {}, self.on_add_parent_ok)
        except Exception as error:
            messagebox.showerror("Ошибка", f"Не удалось открыть форму: {error}")

    def on_add_parent_ok(self, win, values) -> None:
        try:
            name = _required(values["name"], "Название")
            manager = values["manager"].strip() or None
            phone = values["phone"].strip() or None
            new_id = add_supplier(self.db_path, name, manager, phone)
            win.destroy()
            self._refresh_all()
            self.status_var.set(f"Добавлен поставщик id={new_id}")
            messagebox.showinfo("Готово", f"Поставщик «{name}» добавлен (id={new_id}).")
        except ValueError as error:
            messagebox.showerror("Ошибка ввода", str(error))
        except Exception as error:
            messagebox.showerror("Ошибка базы данных", f"Не удалось добавить поставщика: {error}")

    def on_add_child(self) -> None:
        try:
            initial = {}
            supplier_id = self._current_supplier_id()
            if supplier_id is not None:
                initial["supplier_id"] = str(supplier_id)
            self._open_form("Новый товар", PRODUCT_FIELDS, initial, self.on_add_child_ok)
        except Exception as error:
            messagebox.showerror("Ошибка", f"Не удалось открыть форму: {error}")

    def _current_supplier_id(self):
        table, record_id = self._selected()
        if table == PARENT:
            return record_id
        if table == CHILD:
            row = get_by_id(self.db_path, CHILD, record_id)
            return row[4] if row else None
        return None

    def on_add_child_ok(self, win, values) -> None:
        try:
            name = _required(values["name"], "Наименование")
            quantity = _to_int(values["quantity"], "Количество", minimum=0)
            price = _to_price(values["price"])
            supplier_id = _to_int(values["supplier_id"], "ID поставщика")
            new_id = add_product(self.db_path, name, quantity, price, supplier_id)
            if new_id is None:
                messagebox.showerror(
                    "Поставщик не найден",
                    f"Не удалось добавить товар: поставщика с id={supplier_id} нет в таблице.\n"
                    "Укажите существующий id (выберите поставщика в левой таблице).",
                )
                return
            win.destroy()
            self._refresh_all()
            self.status_var.set(f"Добавлен товар id={new_id}")
            messagebox.showinfo("Готово", f"Товар «{name}» добавлен (id={new_id}).")
        except ValueError as error:
            messagebox.showerror("Ошибка ввода", str(error))
        except Exception as error:
            messagebox.showerror("Ошибка базы данных", f"Не удалось добавить товар: {error}")

    def on_edit_selected(self) -> None:
        try:
            table, record_id = self._selected()
            if table is None:
                messagebox.showinfo("Правка", "Выберите запись в одной из таблиц.")
                return
            row = get_by_id(self.db_path, table, record_id)
            if row is None:
                messagebox.showerror("Запись не найдена", f"Записи с id={record_id} уже нет в БД.")
                self._refresh_all()
                return
            if table == PARENT:
                fields = SUPPLIER_FIELDS
                initial = {"name": row[1], "manager": row[2] or "", "phone": row[3] or ""}
                title = f"Правка поставщика id={record_id}"
            else:
                fields = PRODUCT_FIELDS
                initial = {
                    "name": row[1],
                    "quantity": str(row[2]),
                    "price": str(row[3]),
                    "supplier_id": str(row[4]),
                }
                title = f"Правка товара id={record_id}"
            self._open_form(
                title,
                fields,
                initial,
                lambda win, values: self.on_edit_ok(win, table, record_id, values),
            )
        except Exception as error:
            messagebox.showerror("Ошибка", f"Не удалось открыть правку: {error}")

    def on_edit_ok(self, win, table, record_id, values) -> None:
        try:
            if table == PARENT:
                changes = {
                    "name": _required(values["name"], "Название"),
                    "manager": values["manager"].strip() or None,
                    "phone": values["phone"].strip() or None,
                }
                failure = "Не удалось обновить поставщика: запись не найдена."
            else:
                changes = {
                    "name": _required(values["name"], "Наименование"),
                    "quantity": _to_int(values["quantity"], "Количество", minimum=0),
                    "price": _to_price(values["price"]),
                    "supplier_id": _to_int(values["supplier_id"], "ID поставщика"),
                }
                failure = (
                    "Не удалось обновить товар: запись не найдена "
                    f"или поставщика с id={changes['supplier_id']} нет."
                )
            if update_record(self.db_path, table, record_id, **changes):
                win.destroy()
                self._refresh_all()
                self.status_var.set(f"Обновлена запись id={record_id}")
                messagebox.showinfo("Готово", f"Запись id={record_id} обновлена.")
            else:
                messagebox.showerror("Не удалось обновить", failure)
        except ValueError as error:
            messagebox.showerror("Ошибка ввода", str(error))
        except Exception as error:
            messagebox.showerror("Ошибка базы данных", f"Не удалось обновить запись: {error}")

    def on_delete_selected(self) -> None:
        try:
            table, record_id = self._selected()
            if table is None:
                messagebox.showinfo("Удаление", "Выберите запись в одной из таблиц.")
                return
            what = "поставщика" if table == PARENT else "товар"
            if not messagebox.askyesno("Подтверждение", f"Удалить {what} с id={record_id}?"):
                return
            if delete_record(self.db_path, table, record_id):
                self._refresh_all()
                self.status_var.set(f"Удалена запись id={record_id}")
            elif get_by_id(self.db_path, table, record_id) is None:
                messagebox.showerror("Запись не найдена", f"Записи с id={record_id} уже нет в БД.")
                self._refresh_all()
            else:
                messagebox.showerror(
                    "Нельзя удалить",
                    "Нельзя удалить: сначала удалите связанные записи "
                    "(товары этого поставщика).",
                )
        except Exception as error:
            messagebox.showerror("Ошибка базы данных", f"Не удалось удалить запись: {error}")

    def on_search(self) -> None:
        try:
            keyword = self.search_var.get().strip()
            rows = search_child_by_keyword(self.db_path, keyword)
            self._fill(self.tree_child, rows)
            suffix = f" по запросу «{keyword}»" if keyword else ""
            self.status_var.set(f"Найдено товаров: {len(rows)}{suffix}")
            if not rows:
                messagebox.showinfo("Поиск", "Найдено: 0")
        except Exception as error:
            messagebox.showerror("Ошибка поиска", f"Не удалось выполнить поиск: {error}")

    def on_reset(self) -> None:
        try:
            self.search_var.set("")
            self._refresh_all()
        except Exception as error:
            messagebox.showerror("Ошибка базы данных", f"Не удалось обновить таблицы: {error}")


def main() -> None:
    root = tk.Tk()
    if not DEFAULT_DB_PATH.exists():
        root.withdraw()
        messagebox.showerror(
            "БД не найдена",
            f"Файл {DEFAULT_DB_PATH} не существует.\n\n"
            "Создайте БД:\npython -m shop_db.init_db\npython -m shop_db.seed_data",
        )
        root.destroy()
        return
    ShopApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
