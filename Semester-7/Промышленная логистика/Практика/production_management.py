"""Учебная система управления производством. Студенческая версия с шестью незаполненными заданиями.

Запуск: python production_management_lab.py
Требования: Python 3.10+ и Tkinter (обычно входит в поставку Python).

Данные можно сохранить в JSON-файл кнопкой «Сохранить проект».
Это учебная модель, а не промышленная MES/ERP-система.
"""
from __future__ import annotations

import csv
import json
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

APP_TITLE = "Учебная система управления производством"
SHIFT_MINUTES = 480

# Справочник материалов и начальные остатки. Единицы условно соответствуют
# потребности на одну пару готовой обуви.
MATERIALS: dict[str, dict[str, Any]] = {
    "MAT-001": {"name": "Подошва PU", "unit": "пар", "unit_cost": 420.0, "initial_stock": 55, "min_stock": 15},
    "MAT-002": {"name": "Стелька формованная", "unit": "пар", "unit_cost": 160.0, "initial_stock": 40, "min_stock": 15},
    "MAT-003": {"name": "Кожаный верх", "unit": "компл.", "unit_cost": 1250.0, "initial_stock": 33, "min_stock": 12},
    "COMP-001": {"name": "Шнурки", "unit": "пар", "unit_cost": 35.0, "initial_stock": 120, "min_stock": 30},
    "PACK-001": {"name": "Коробка обувная", "unit": "шт.", "unit_cost": 55.0, "initial_stock": 50, "min_stock": 20},
}

# Рабочие центры: число условных параллельных рабочих мест.
WORK_CENTERS: dict[str, dict[str, Any]] = {
    "Раскройный участок": {"stations": 2},
    "Швейный участок": {"stations": 4},
    "Затяжной участок": {"stations": 2},
    "Сборочный участок": {"stations": 2},
    "Контроль качества": {"stations": 1},
    "Упаковка": {"stations": 1},
}

# Маршрут задаёт технологическую последовательность и нормативное время на пару.
def _route(variant: str = "boot") -> list[dict[str, Any]]:
    if variant == "lowshoe":
        rows = [
            ("OP-01", "Раскрой деталей верха", "Раскройный участок", 0.7),
            ("OP-02", "Пошив заготовки", "Швейный участок", 2.8),
            ("OP-03", "Затяжка на колодку", "Затяжной участок", 2.0),
            ("OP-04", "Крепление подошвы", "Сборочный участок", 1.5),
            ("OP-05", "Контроль качества", "Контроль качества", 0.5),
            ("OP-06", "Упаковка", "Упаковка", 0.4),
        ]
    elif variant == "recovery":
        rows = [
            ("OP-01", "Подготовка деталей", "Раскройный участок", 0.9),
            ("OP-02", "Сборка верха", "Швейный участок", 3.4),
            ("OP-04", "Монтаж подошвы", "Сборочный участок", 2.2),
            ("OP-05", "Контроль качества", "Контроль качества", 0.8),
            ("OP-06", "Упаковка", "Упаковка", 0.4),
        ]
    else:
        rows = [
            ("OP-01", "Раскрой деталей верха", "Раскройный участок", 0.8),
            ("OP-02", "Пошив заготовки", "Швейный участок", 3.2),
            ("OP-03", "Затяжка на колодку", "Затяжной участок", 2.4),
            ("OP-04", "Крепление подошвы", "Сборочный участок", 1.7),
            ("OP-05", "Контроль качества", "Контроль качества", 0.5),
            ("OP-06", "Упаковка", "Упаковка", 0.4),
        ]
    return [
        {"code": code, "name": name, "work_center": center, "minutes_per_unit": mins}
        for code, name, center, mins in rows
    ]

PRODUCTS: dict[str, dict[str, Any]] = {
    "FG-001": {
        "name": "Ботинки рабочие", "unit": "пар", "variant": "boot",
        "bom": {"MAT-001": 1, "MAT-002": 1, "MAT-003": 1, "COMP-001": 1, "PACK-001": 1},
    },
    "FG-002": {
        "name": "Полуботинки рабочие", "unit": "пар", "variant": "lowshoe",
        "bom": {"MAT-001": 1, "MAT-002": 1, "MAT-003": 1, "COMP-001": 1, "PACK-001": 1},
    },
    "FG-003": {
        "name": "Обувь послеоперационная", "unit": "пар", "variant": "recovery",
        "bom": {"MAT-001": 1, "MAT-002": 1, "MAT-003": 1, "PACK-001": 1},
    },
}

PRIORITY_RANK = {"Срочный": 0, "Высокий": 1, "Обычный": 2}
TERMINAL_STATUSES = {"Завершён", "Отменён"}


class ProductionModel:
    """Правила учёта материалов, производственных заказов и выполнения операций."""

    def __init__(self) -> None:
        self.material_stock: dict[str, int] = {
            code: int(data["initial_stock"]) for code, data in MATERIALS.items()
        }
        self.finished_stock: dict[str, int] = {code: 0 for code in PRODUCTS}
        self.orders: dict[str, dict[str, Any]] = {}
        self.ledger: list[dict[str, Any]] = []
        self.next_order = 1001
        self.next_doc = 1
        for code, qty in self.material_stock.items():
            self._log("Начальный остаток материала", f"ОС-{self.next_doc:04d}", code, qty,
                      "Начальные данные", "Склад материалов", "Загрузка учебного остатка")
            self.next_doc += 1

    def _time(self) -> str:
        return datetime.now().strftime("%d.%m.%Y %H:%M:%S")

    def document(self, prefix: str) -> str:
        result = f"{prefix}-{self.next_doc:04d}"
        self.next_doc += 1
        return result

    def _log(self, operation: str, document: str, item: str, qty: int,
             source: str, destination: str, details: str = "") -> None:
        self.ledger.append({
            "time": self._time(), "operation": operation, "document": document,
            "item": item, "qty": qty, "source": source, "destination": destination,
            "details": details,
        })

    def material_reserved_total(self, material_code: str) -> int:
        return sum(
            int(order.get("material_reserved", {}).get(material_code, 0))
            for order in self.orders.values()
            if order.get("status") not in TERMINAL_STATUSES and not order.get("materials_consumed")
        )

    def material_available(self, material_code: str) -> int:
        stock = self.material_stock.get(material_code, 0)
        # ЗАДАНИЕ 2. Замените следующие 2 строки расчётом доступного остатка.
        reserved = self.material_reserved_total(material_code)
        return stock - reserved

    def material_value(self) -> float:
        return sum(self.material_stock[code] * MATERIALS[code]["unit_cost"] for code in MATERIALS)

    def required_materials(self, product_code: str, qty: int) -> dict[str, int]:
        if product_code not in PRODUCTS:
            raise ValueError("Выберите готовое изделие из справочника.")
        if qty <= 0:
            raise ValueError("Количество должно быть положительным целым числом.")
        requirements: dict[str, int] = {}
        # ЗАДАНИЕ 1. Вставьте сюда 2 строки: переберите спецификацию и рассчитайте общий расход.
        for code, per_unit in PRODUCTS[product_code]["bom"].items():
            requirements[code] = qty * per_unit
        return requirements

    def create_order(self, customer: str, product_code: str, qty: int,
                     priority: str, due_date: str) -> str:
        customer = customer.strip()
        if not customer:
            raise ValueError("Укажите заказчика или подразделение-заказчика.")
        if product_code not in PRODUCTS:
            raise ValueError("Выберите изделие.")
        if qty <= 0:
            raise ValueError("Количество в заказе должно быть положительным целым числом.")
        if priority not in PRIORITY_RANK:
            raise ValueError("Укажите корректный приоритет.")
        try:
            datetime.strptime(due_date.strip(), "%d.%m.%Y")
        except ValueError as exc:
            raise ValueError("Срок выполнения укажите в формате ДД.ММ.ГГГГ, например 30.10.2026.") from exc

        order_id = f"ПЗ-{self.next_order}"
        self.next_order += 1
        route = _route(PRODUCTS[product_code]["variant"])
        steps = []
        for step in route:
            steps.append({
                **step, "processed": 0, "good": 0, "defect": 0,
                "actual_minutes": 0.0,
            })
        self.orders[order_id] = {
            "id": order_id, "customer": customer, "product": product_code,
            "qty": qty, "priority": priority, "due_date": due_date.strip(),
            "created": datetime.now().strftime("%d.%m.%Y %H:%M"),
            "status": "Планируется", "material_reserved": {},
            "materials_consumed": False, "steps": steps,
        }
        self._log("Создание производственного заказа", order_id, product_code, qty,
                  customer, "План производства", f"Приоритет: {priority}; срок: {due_date}")
        return order_id

    def reserve_materials(self, order_id: str) -> str:
        if order_id not in self.orders:
            raise ValueError("Производственный заказ не найден.")
        order = self.orders[order_id]
        if order["status"] in TERMINAL_STATUSES or order["materials_consumed"]:
            raise ValueError("Для завершённого, отменённого или уже запущенного заказа резервирование недоступно.")
        if order.get("material_reserved"):
            raise ValueError("Материалы для этого заказа уже зарезервированы. Запустите заказ или отмените его.")
        needs = self.required_materials(order["product"], order["qty"])
        shortages = []
        for code, required in needs.items():
            available = self.material_available(code)
            if required > available:
                shortages.append(
                    f"• {MATERIALS[code]['name']}: требуется {required}, доступно {available}, дефицит {required - available} {MATERIALS[code]['unit']}"
                )
        if shortages:
            raise ValueError("Нельзя зарезервировать комплект: недостаточно материалов.\n\n" + "\n".join(shortages))
        order["material_reserved"] = dict(needs)
        order["status"] = "Материалы зарезервированы"
        doc = self.document("РМ")
        self._log("Резервирование материалов", doc, order["product"], order["qty"],
                  "Склад материалов", order_id,
                  "; ".join(f"{MATERIALS[c]['name']}: {q}" for c, q in needs.items()))
        return doc

    def start_order(self, order_id: str) -> str:
        if order_id not in self.orders:
            raise ValueError("Производственный заказ не найден.")
        order = self.orders[order_id]
        if order["status"] != "Материалы зарезервированы":
            raise ValueError("Сначала полностью зарезервируйте материалы для заказа.")
        needs = self.required_materials(order["product"], order["qty"])
        for code, required in needs.items():
            if order.get("material_reserved", {}).get(code, 0) < required:
                raise ValueError("Резерв материалов неполный. Повторите резервирование после проверки остатков.")
        for code, required in needs.items():
            if self.material_stock[code] < required:
                raise ValueError(f"Недостаточный физический остаток: {MATERIALS[code]['name']}.")
        for code, required in needs.items():
            self.material_stock[code] -= required
        order["material_reserved"] = {}
        order["materials_consumed"] = True
        order["status"] = "В производстве"
        doc = self.document("ЗП")
        self._log("Запуск в производство", doc, order["product"], order["qty"],
                  "Склад материалов", order_id,
                  "Материалы списаны в производственный заказ")
        return doc

    def cancel_order(self, order_id: str) -> str:
        if order_id not in self.orders:
            raise ValueError("Производственный заказ не найден.")
        order = self.orders[order_id]
        if order["status"] in TERMINAL_STATUSES:
            raise ValueError("Заказ уже завершён или отменён.")
        if order["materials_consumed"]:
            raise ValueError("Нельзя отменить запущенный заказ: материалы уже списаны. В учебной версии оформите отдельное решение вручную.")
        order["material_reserved"] = {}
        order["status"] = "Отменён"
        doc = self.document("ОТМ")
        self._log("Отмена производственного заказа", doc, order["product"], order["qty"],
                  order_id, "—", "Резерв материалов освобождён")
        return doc

    def step_input(self, order: dict[str, Any], step_index: int) -> int:
        if step_index == 0:
            return int(order["qty"])
        return int(order["steps"][step_index - 1]["good"])

    def step_available(self, order: dict[str, Any], step_index: int) -> int:
        step = order["steps"][step_index]
        return max(0, self.step_input(order, step_index) - int(step["processed"]))

    def order_progress(self, order: dict[str, Any]) -> float:
        if order["status"] == "Завершён":
            return 100.0
        if not order.get("materials_consumed"):
            return 0.0
        total_steps = max(1, len(order["steps"]))
        # Доля выполненной работы по нормо-минутам, а не по числу операций.
        total_work = sum(order["qty"] * step["minutes_per_unit"] for step in order["steps"])
        if total_work <= 0:
            return 0.0
        # ЗАДАНИЕ 3. Замените следующие 2 строки: вычислите выполненные нормо-минуты и процент прогресса.
        done_work = sum(step["processed"] * step["minutes_per_unit"] for step in order["steps"])
        return min(100.0, 100 * done_work / total_work)

    def total_defects(self, order: dict[str, Any]) -> int:
        return sum(int(step["defect"]) for step in order["steps"])

    def finished_good(self, order: dict[str, Any]) -> int:
        return int(order["steps"][-1]["good"]) if order["steps"] else 0

    def _is_complete(self, order: dict[str, Any]) -> bool:
        for i, step in enumerate(order["steps"]):
            if int(step["processed"]) != self.step_input(order, i):
                return False
        return True

    def register_operation(self, order_id: str, step_index: int, good_qty: int,
                           defect_qty: int, actual_minutes: float = 0.0,
                           note: str = "") -> str:
        if order_id not in self.orders:
            raise ValueError("Производственный заказ не найден.")
        order = self.orders[order_id]
        if order["status"] != "В производстве":
            raise ValueError("Выполнять операции можно только для заказа со статусом «В производстве».")
        if step_index < 0 or step_index >= len(order["steps"]):
            raise ValueError("Выберите технологическую операцию.")
        if good_qty < 0 or defect_qty < 0:
            raise ValueError("Количество годных изделий и брака не может быть отрицательным.")
        total = good_qty + defect_qty  # ЗАДАНИЕ 4, строка 1: вычислите объём, поступивший на операцию.
        if total <= 0:
            raise ValueError("Укажите количество годных изделий и/или брака больше нуля.")
        if actual_minutes < 0:
            raise ValueError("Фактическое время не может быть отрицательным.")
        step = order["steps"][step_index]
        available = self.step_available(order, step_index)
        if total > available:
            # ЗАДАНИЕ 4, строка 2: вместо pass добавьте отказ с сообщением об ошибке.
            raise ValueError("Недостаточно доступных изделий на операции.")
        if order["steps"][step_index].get("processed", 0) + total > self.step_input(order, step_index):
            raise ValueError("Количество превышает входной объём операции.")

        step["processed"] += total
        step["good"] += good_qty
        step["defect"] += defect_qty
        step["actual_minutes"] += actual_minutes
        if step_index == len(order["steps"]) - 1 and good_qty:
            self.finished_stock[order["product"]] = self.finished_stock.get(order["product"], 0) + good_qty

        doc = self.document("ОП")
        expected = total * float(step["minutes_per_unit"])
        detail = (
            f"Операция: {step['name']}; годно: {good_qty}; брак: {defect_qty}; "
            f"норматив: {expected:.1f} мин; факт: {actual_minutes:.1f} мин"
        )
        if note.strip():
            detail += f"; примечание: {note.strip()}"
        self._log("Выполнение операции", doc, order["product"], total,
                  order_id, step["work_center"], detail)
        if self._is_complete(order):
            order["status"] = "Завершён"
            self._log("Завершение производственного заказа", order_id, order["product"],
                      self.finished_good(order), "Производство", "Склад готовой продукции",
                      f"План: {order['qty']}; годный выпуск: {self.finished_good(order)}; брак по операциям: {self.total_defects(order)}")
        return doc

    def receive_material(self, material_code: str, qty: int, note: str = "") -> str:
        if material_code not in MATERIALS:
            raise ValueError("Выберите материал из справочника.")
        if qty <= 0:
            raise ValueError("Количество поступления должно быть положительным целым числом.")
        self.material_stock[material_code] += qty
        doc = self.document("ПРХ")
        self._log("Поступление материала", doc, material_code, qty, "Поставщик",
                  "Склад материалов", note.strip())
        return doc

    def open_orders(self) -> list[dict[str, Any]]:
        active = [o for o in self.orders.values() if o["status"] not in TERMINAL_STATUSES]
        return sorted(active, key=lambda o: (PRIORITY_RANK.get(o["priority"], 9), o["due_date"], o["id"]))

    def workcenter_load(self) -> list[dict[str, Any]]:
        loads = {name: 0.0 for name in WORK_CENTERS}
        order_counts = {name: 0 for name in WORK_CENTERS}
        for order in self.orders.values():
            if order["status"] in TERMINAL_STATUSES:
                continue
            for step in order["steps"]:
                # ЗАДАНИЕ 5. Замените следующие 2 строки расчётом объёма и трудоёмкости остатка.
                remaining = max(0, order["qty"] - step["processed"])
                required_minutes = remaining * step["minutes_per_unit"]
                loads[step["work_center"]] += required_minutes
                if remaining > 0:
                    order_counts[step["work_center"]] += 1
        result = []
        for center, data in WORK_CENTERS.items():
            capacity = data["stations"] * SHIFT_MINUTES
            required = loads[center]
            result.append({
                "center": center, "stations": data["stations"], "required": round(required, 1),
                "capacity": capacity, "load_pct": round(100 * required / capacity, 1) if capacity else 0,
                "orders": order_counts[center],
            })
        return result

    def operation_performance(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for order in self.orders.values():
            for i, step in enumerate(order["steps"]):
                if step["processed"] <= 0:
                    continue
                standard = float(step["processed"]) * float(step["minutes_per_unit"])
                actual = float(step["actual_minutes"])
                efficiency = None
                # ЗАДАНИЕ 6. Замените следующие 2 строки расчётом эффективности при фактическом времени > 0.
                if actual > 0:
                    efficiency = round(100 * standard / actual, 2)
                rows.append({
                    "time": order["created"], "order": order["id"],
                    "product": PRODUCTS[order["product"]]["name"], "operation": step["name"],
                    "center": step["work_center"], "processed": int(step["processed"]),
                    "good": int(step["good"]), "defect": int(step["defect"]),
                    "standard": round(standard, 1), "actual": round(actual, 1),
                    "efficiency": efficiency,
                })
        return rows

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": 1, "material_stock": self.material_stock,
            "finished_stock": self.finished_stock, "orders": self.orders,
            "ledger": self.ledger, "next_order": self.next_order, "next_doc": self.next_doc,
        }

    def load_dict(self, data: dict[str, Any]) -> None:
        if data.get("version") != 1:
            raise ValueError("Формат файла проекта неизвестен или не поддерживается.")
        material_stock = data.get("material_stock", {})
        finished_stock = data.get("finished_stock", {})
        orders = data.get("orders", {})
        ledger = data.get("ledger", [])
        if not all(code in MATERIALS for code in material_stock):
            raise ValueError("В проекте обнаружен неизвестный код материала.")
        if not all(code in PRODUCTS for code in finished_stock):
            raise ValueError("В проекте обнаружен неизвестный код изделия.")
        if not isinstance(orders, dict) or not isinstance(ledger, list):
            raise ValueError("Структура данных проекта повреждена.")
        self.material_stock = {code: int(material_stock.get(code, 0)) for code in MATERIALS}
        self.finished_stock = {code: int(finished_stock.get(code, 0)) for code in PRODUCTS}
        self.orders = orders
        self.ledger = ledger
        self.next_order = int(data.get("next_order", 1001))
        self.next_doc = int(data.get("next_doc", 1))


class ProductionApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("1390x860")
        self.root.minsize(1120, 720)
        self.model = ProductionModel()
        self.selected_order_id: str | None = None
        self.active_project_path: str | None = None

        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Title.TLabel", font=("Segoe UI", 17, "bold"))
        style.configure("Section.TLabel", font=("Segoe UI", 11, "bold"))
        style.configure("KPI.TLabel", font=("Segoe UI", 16, "bold"))
        style.configure("KPIName.TLabel", font=("Segoe UI", 9))
        style.configure("Treeview", rowheight=25)
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))

        self._build_topbar()
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=(0, 8))
        self._build_overview_tab()
        self._build_orders_tab()
        self._build_materials_tab()
        self._build_execution_tab()
        self._build_technology_tab()
        self._build_reports_tab()
        self.status_var = tk.StringVar(value="Готово. Все данные являются учебными.")
        ttk.Label(root, textvariable=self.status_var, anchor="w", relief="sunken").pack(fill="x", side="bottom")
        self.refresh_all()

    # ---------- top bar / common helpers ----------
    def _build_topbar(self) -> None:
        bar = ttk.Frame(self.root, padding=(10, 8, 10, 8))
        bar.pack(fill="x")
        ttk.Label(bar, text=APP_TITLE, style="Title.TLabel").pack(side="left", padx=(0, 20))
        ttk.Button(bar, text="Сохранить проект", command=self.save_project).pack(side="right", padx=3)
        ttk.Button(bar, text="Открыть проект", command=self.load_project).pack(side="right", padx=3)
        ttk.Button(bar, text="Новый учебный сеанс", command=self.reset_project).pack(side="right", padx=3)

    def _tab(self, title: str) -> ttk.Frame:
        frame = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(frame, text=title)
        return frame

    @staticmethod
    def _tree(parent: tk.Widget, columns: list[tuple[str, str, int]], height: int = 10) -> ttk.Treeview:
        tree = ttk.Treeview(parent, columns=[col[0] for col in columns], show="headings", height=height)
        for key, title, width in columns:
            tree.heading(key, text=title)
            tree.column(key, width=width, minwidth=60, anchor="w", stretch=True)
        yscroll = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=yscroll.set)
        tree.grid(row=0, column=0, sticky="nsew")
        yscroll.grid(row=0, column=1, sticky="ns")
        parent.rowconfigure(0, weight=1)
        parent.columnconfigure(0, weight=1)
        return tree

    def _message_error(self, exc: Exception) -> None:
        messagebox.showerror("Операция не выполнена", str(exc), parent=self.root)
        self.status_var.set(f"Ошибка: {exc}")

    def _selected_order_from_tree(self, tree: ttk.Treeview) -> str | None:
        selected = tree.selection()
        if not selected:
            messagebox.showinfo("Выбор заказа", "Сначала выберите производственный заказ в таблице.", parent=self.root)
            return None
        values = tree.item(selected[0], "values")
        if not values:
            return None
        return str(values[0])

    # ---------- overview ----------
    def _build_overview_tab(self) -> None:
        tab = self._tab("Обзор производства")
        ttk.Label(tab, text="Состояние производственной системы", style="Section.TLabel").pack(anchor="w", pady=(0, 8))
        cards = ttk.Frame(tab)
        cards.pack(fill="x", pady=(0, 12))
        self.kpi_vars: dict[str, tk.StringVar] = {}
        kpis = [
            ("open", "Открытые заказы"), ("production", "В производстве"),
            ("finished", "Готовая продукция, пар"), ("materials", "Стоимость материалов, ₽"),
            ("yield", "Средний выход годных, %"),
        ]
        for col, (key, title) in enumerate(kpis):
            box = ttk.LabelFrame(cards, text=title, padding=10)
            box.grid(row=0, column=col, padx=4, sticky="nsew")
            val = tk.StringVar(value="0")
            self.kpi_vars[key] = val
            ttk.Label(box, textvariable=val, style="KPI.TLabel").pack(anchor="w")
            cards.columnconfigure(col, weight=1)
        ttk.Label(tab, text="Очередь производственных заказов", style="Section.TLabel").pack(anchor="w", pady=(6, 6))
        table_frame = ttk.Frame(tab)
        table_frame.pack(fill="both", expand=True)
        self.overview_tree = self._tree(table_frame, [
            ("id", "Заказ", 90), ("product", "Изделие", 180), ("qty", "План, пар", 75),
            ("good", "Годный выпуск", 95), ("progress", "Прогресс, %", 90),
            ("priority", "Приоритет", 90), ("due", "Срок", 100), ("status", "Статус", 180),
        ], height=14)
        self.overview_tree.bind("<Double-1>", self._open_selected_order)
        ttk.Label(tab, text="Совет: выберите заказ на вкладке «Производственные заказы», затем зарезервируйте материалы и запустите его.", wraplength=1200).pack(anchor="w", pady=(9, 0))

    def _open_selected_order(self, _event: Any = None) -> None:
        order_id = self._selected_order_from_tree(self.overview_tree)
        if not order_id:
            return
        self.selected_order_id = order_id
        self.notebook.select(self.orders_tab)
        self.refresh_all()
        self._select_order_in_orders(order_id)

    # ---------- orders ----------
    def _build_orders_tab(self) -> None:
        tab = self._tab("Производственные заказы")
        self.orders_tab = tab
        form = ttk.LabelFrame(tab, text="Создание производственного заказа", padding=10)
        form.pack(fill="x", pady=(0, 10))
        self.customer_var = tk.StringVar(value="ООО Промзаказ")
        self.product_var = tk.StringVar(value="FG-001")
        self.order_qty_var = tk.StringVar(value="10")
        self.priority_var = tk.StringVar(value="Обычный")
        self.due_var = tk.StringVar(value=(datetime.now() + timedelta(days=14)).strftime("%d.%m.%Y"))
        ttk.Label(form, text="Заказчик").grid(row=0, column=0, sticky="w", padx=4, pady=3)
        ttk.Entry(form, textvariable=self.customer_var, width=24).grid(row=1, column=0, padx=4, pady=3, sticky="ew")
        ttk.Label(form, text="Изделие").grid(row=0, column=1, sticky="w", padx=4, pady=3)
        self.product_combo = ttk.Combobox(form, textvariable=self.product_var, state="readonly", width=28,
                                          values=[f"{c} — {d['name']}" for c, d in PRODUCTS.items()])
        self.product_combo.grid(row=1, column=1, padx=4, pady=3, sticky="ew")
        self.product_combo.current(0)
        self.product_combo.bind("<<ComboboxSelected>>", self._parse_product_selection)
        ttk.Label(form, text="Количество, пар").grid(row=0, column=2, sticky="w", padx=4, pady=3)
        ttk.Entry(form, textvariable=self.order_qty_var, width=12).grid(row=1, column=2, padx=4, pady=3, sticky="ew")
        ttk.Label(form, text="Приоритет").grid(row=0, column=3, sticky="w", padx=4, pady=3)
        ttk.Combobox(form, textvariable=self.priority_var, state="readonly", values=list(PRIORITY_RANK), width=14).grid(row=1, column=3, padx=4, pady=3, sticky="ew")
        ttk.Label(form, text="Срок, ДД.ММ.ГГГГ").grid(row=0, column=4, sticky="w", padx=4, pady=3)
        ttk.Entry(form, textvariable=self.due_var, width=15).grid(row=1, column=4, padx=4, pady=3, sticky="ew")
        ttk.Button(form, text="Создать заказ", command=self.create_order).grid(row=1, column=5, padx=(12, 4), pady=3)
        for c in range(6):
            form.columnconfigure(c, weight=1 if c in (0, 1) else 0)

        ttk.Label(tab, text="Список заказов. Выберите строку перед выполнением действий.", style="Section.TLabel").pack(anchor="w", pady=(0, 5))
        frame = ttk.Frame(tab)
        frame.pack(fill="both", expand=True)
        self.orders_tree = self._tree(frame, [
            ("id", "Заказ", 85), ("customer", "Заказчик", 150), ("product", "Изделие", 175),
            ("qty", "План, пар", 70), ("reserved", "Материалы зарезервированы", 145),
            ("good", "Годный выпуск", 90), ("priority", "Приоритет", 90),
            ("due", "Срок", 100), ("status", "Статус", 190),
        ], height=12)
        self.orders_tree.bind("<<TreeviewSelect>>", self.on_order_selected)
        buttons = ttk.Frame(tab)
        buttons.pack(fill="x", pady=(8, 0))
        ttk.Button(buttons, text="Показать потребность", command=self.show_selected_bom).pack(side="left", padx=3)
        ttk.Button(buttons, text="Зарезервировать материалы", command=self.reserve_selected).pack(side="left", padx=3)
        ttk.Button(buttons, text="Запустить в производство", command=self.start_selected).pack(side="left", padx=3)
        ttk.Button(buttons, text="Отменить заказ", command=self.cancel_selected).pack(side="left", padx=3)

    def _parse_product_selection(self, _event: Any = None) -> None:
        value = self.product_combo.get()
        code = value.split(" — ", 1)[0].strip()
        # Сохраняем человекочитаемое значение в поле; при обработке заказа
        # код извлекается из строки перед разделителем « — ».
        return

    def create_order(self) -> None:
        try:
            product_code = self.product_var.get().split(" — ", 1)[0].strip()
            qty = int(self.order_qty_var.get().strip())
            order_id = self.model.create_order(self.customer_var.get(), product_code, qty,
                                               self.priority_var.get(), self.due_var.get())
            self.selected_order_id = order_id
            self.refresh_all()
            self._select_order_in_orders(order_id)
            self.status_var.set(f"Создан производственный заказ {order_id}.")
            messagebox.showinfo("Заказ создан", f"Создан заказ {order_id}.\nСледующий шаг — проверить потребность в материалах.", parent=self.root)
        except Exception as exc:
            self._message_error(exc)

    def _select_order_in_orders(self, order_id: str) -> None:
        for item in self.orders_tree.get_children():
            if self.orders_tree.item(item, "values")[0] == order_id:
                self.orders_tree.selection_set(item)
                self.orders_tree.focus(item)
                self.orders_tree.see(item)
                self.selected_order_id = order_id
                break

    def on_order_selected(self, _event: Any = None) -> None:
        item = self.orders_tree.selection()
        if item:
            values = self.orders_tree.item(item[0], "values")
            if values:
                self.selected_order_id = str(values[0])
                self.execution_order_var.set(self.selected_order_id)
                self.on_execution_order_changed()

    def _get_selected_order(self) -> dict[str, Any] | None:
        if not self.selected_order_id or self.selected_order_id not in self.model.orders:
            messagebox.showinfo("Выбор заказа", "Выберите производственный заказ в таблице.", parent=self.root)
            return None
        return self.model.orders[self.selected_order_id]

    def show_selected_bom(self) -> None:
        order = self._get_selected_order()
        if not order:
            return
        needs = self.model.required_materials(order["product"], order["qty"])
        lines = []
        for code, qty in needs.items():
            available = self.model.material_available(code)
            unit = MATERIALS[code]["unit"]
            missing = max(0, qty - available)
            lines.append(f"{MATERIALS[code]['name']}: {qty} {unit}; доступно {available}; дефицит {missing}")
        messagebox.showinfo(f"Потребность — {order['id']}", "\n".join(lines), parent=self.root)
        self.notebook.select(self.materials_tab)
        self.bom_product_var.set(order["product"])
        self.bom_qty_var.set(str(order["qty"]))
        self.calculate_bom()

    def reserve_selected(self) -> None:
        order = self._get_selected_order()
        if not order:
            return
        try:
            doc = self.model.reserve_materials(order["id"])
            self.refresh_all()
            self._select_order_in_orders(order["id"])
            self.status_var.set(f"Материалы зарезервированы. Документ {doc}.")
            messagebox.showinfo("Резервирование выполнено", f"Документ: {doc}\nМатериалы закреплены за заказом {order['id']}.", parent=self.root)
        except Exception as exc:
            self._message_error(exc)

    def start_selected(self) -> None:
        order = self._get_selected_order()
        if not order:
            return
        try:
            doc = self.model.start_order(order["id"])
            self.refresh_all()
            self._select_order_in_orders(order["id"])
            self.execution_order_var.set(order["id"])
            self.on_execution_order_changed()
            self.notebook.select(self.execution_tab)
            self.status_var.set(f"Заказ {order['id']} запущен. Материалы списаны по документу {doc}.")
            messagebox.showinfo("Заказ запущен", f"Заказ {order['id']} переведён в производство.\nДокумент списания: {doc}.", parent=self.root)
        except Exception as exc:
            self._message_error(exc)

    def cancel_selected(self) -> None:
        order = self._get_selected_order()
        if not order:
            return
        if not messagebox.askyesno("Отмена заказа", f"Отменить заказ {order['id']}?", parent=self.root):
            return
        try:
            doc = self.model.cancel_order(order["id"])
            self.refresh_all()
            self.status_var.set(f"Заказ отменён. Документ {doc}.")
        except Exception as exc:
            self._message_error(exc)

    # ---------- materials ----------
    def _build_materials_tab(self) -> None:
        tab = self._tab("Материалы")
        self.materials_tab = tab
        top = ttk.Frame(tab)
        top.pack(fill="x", pady=(0, 10))
        receive = ttk.LabelFrame(top, text="Поступление материала", padding=9)
        receive.pack(side="left", fill="both", expand=True, padx=(0, 6))
        self.receive_material_var = tk.StringVar(value="MAT-001")
        self.receive_qty_var = tk.StringVar(value="20")
        self.receive_note_var = tk.StringVar(value="Поставка поставщика")
        ttk.Label(receive, text="Материал").grid(row=0, column=0, sticky="w", padx=4, pady=2)
        self.receive_combo = ttk.Combobox(receive, textvariable=self.receive_material_var, state="readonly", width=26,
                                          values=[f"{c} — {d['name']}" for c, d in MATERIALS.items()])
        self.receive_combo.grid(row=1, column=0, padx=4, pady=2, sticky="ew")
        self.receive_combo.current(0)
        self.receive_combo.bind("<<ComboboxSelected>>", self._parse_material_selection)
        ttk.Label(receive, text="Количество").grid(row=0, column=1, sticky="w", padx=4, pady=2)
        ttk.Entry(receive, textvariable=self.receive_qty_var, width=10).grid(row=1, column=1, padx=4, pady=2)
        ttk.Label(receive, text="Примечание").grid(row=0, column=2, sticky="w", padx=4, pady=2)
        ttk.Entry(receive, textvariable=self.receive_note_var, width=26).grid(row=1, column=2, padx=4, pady=2, sticky="ew")
        ttk.Button(receive, text="Оформить поступление", command=self.receive_material).grid(row=1, column=3, padx=8, pady=2)
        receive.columnconfigure(2, weight=1)

        bom = ttk.LabelFrame(top, text="Расчёт потребности по спецификации", padding=9)
        bom.pack(side="left", fill="both", expand=True, padx=(6, 0))
        self.bom_product_var = tk.StringVar(value="FG-001")
        self.bom_qty_var = tk.StringVar(value="10")
        ttk.Label(bom, text="Изделие").grid(row=0, column=0, sticky="w", padx=4, pady=2)
        self.bom_product_combo = ttk.Combobox(bom, textvariable=self.bom_product_var, state="readonly", width=25,
                                              values=[f"{c} — {d['name']}" for c, d in PRODUCTS.items()])
        self.bom_product_combo.grid(row=1, column=0, padx=4, pady=2, sticky="ew")
        self.bom_product_combo.current(0)
        self.bom_product_combo.bind("<<ComboboxSelected>>", self._parse_bom_product_selection)
        ttk.Label(bom, text="Количество, пар").grid(row=0, column=1, sticky="w", padx=4, pady=2)
        ttk.Entry(bom, textvariable=self.bom_qty_var, width=10).grid(row=1, column=1, padx=4, pady=2)
        ttk.Button(bom, text="Рассчитать", command=self.calculate_bom).grid(row=1, column=2, padx=8, pady=2)
        bom.columnconfigure(0, weight=1)
        ttk.Label(tab, text="Остатки материалов", style="Section.TLabel").pack(anchor="w", pady=(3, 5))
        mat_frame = ttk.Frame(tab)
        mat_frame.pack(fill="both", expand=True, pady=(0, 10))
        self.material_tree = self._tree(mat_frame, [
            ("code", "Код", 90), ("name", "Материал", 200), ("unit", "Ед. изм.", 75),
            ("stock", "Физический остаток", 105), ("reserved", "Зарезервировано", 105),
            ("available", "Доступно", 90), ("min", "Минимум", 80),
            ("unit_cost", "Цена за ед., ₽", 95), ("value", "Стоимость запаса, ₽", 135),
        ], height=8)
        ttk.Label(tab, text="Потребность по выбранной спецификации", style="Section.TLabel").pack(anchor="w", pady=(0, 5))
        req_frame = ttk.Frame(tab)
        req_frame.pack(fill="x")
        self.bom_tree = self._tree(req_frame, [
            ("code", "Код", 90), ("name", "Материал", 200), ("per", "На изделие", 85),
            ("need", "Потребность", 100), ("available", "Доступно", 100), ("short", "Дефицит", 90),
        ], height=5)

    def _parse_material_selection(self, _event: Any = None) -> None:
        value = self.receive_combo.get()
        code = value.split(" — ", 1)[0].strip()
        # Значение сохраняется в человекочитаемом виде; код извлекается при проведении.
        return

    def _parse_bom_product_selection(self, _event: Any = None) -> None:
        code = self.bom_product_combo.get().split(" — ", 1)[0].strip()
        if code in PRODUCTS:
            self.calculate_bom()

    def receive_material(self) -> None:
        try:
            code = self.receive_material_var.get().split(" — ", 1)[0].strip()
            qty = int(self.receive_qty_var.get().strip())
            doc = self.model.receive_material(code, qty, self.receive_note_var.get())
            self.refresh_all()
            self.status_var.set(f"Материал принят на склад. Документ {doc}.")
            messagebox.showinfo("Поступление оформлено", f"Документ: {doc}", parent=self.root)
        except Exception as exc:
            self._message_error(exc)

    def calculate_bom(self) -> None:
        try:
            product_code = self.bom_product_var.get().split(" — ", 1)[0].strip()
            qty = int(self.bom_qty_var.get().strip())
            needs = self.model.required_materials(product_code, qty)
            self.bom_tree.delete(*self.bom_tree.get_children())
            for code, need in needs.items():
                available = self.model.material_available(code)
                per = PRODUCTS[product_code]["bom"][code]
                self.bom_tree.insert("", "end", values=(code, MATERIALS[code]["name"], per, need, available, max(0, need - available)))
            self.status_var.set(f"Спецификация рассчитана для {PRODUCTS[product_code]['name']}, количество {qty} пар.")
        except Exception as exc:
            self._message_error(exc)

    # ---------- execution ----------
    def _build_execution_tab(self) -> None:
        tab = self._tab("Выполнение операций")
        self.execution_tab = tab
        selector = ttk.LabelFrame(tab, text="Производственный заказ и технологическая операция", padding=10)
        selector.pack(fill="x", pady=(0, 8))
        self.execution_order_var = tk.StringVar()
        self.execution_step_var = tk.StringVar()
        self.exec_good_var = tk.StringVar(value="10")
        self.exec_defect_var = tk.StringVar(value="0")
        self.exec_actual_var = tk.StringVar(value="")
        self.exec_note_var = tk.StringVar(value="")
        ttk.Label(selector, text="Заказ").grid(row=0, column=0, sticky="w", padx=4)
        self.execution_order_combo = ttk.Combobox(selector, textvariable=self.execution_order_var, state="readonly", width=18, values=[])
        self.execution_order_combo.grid(row=1, column=0, sticky="ew", padx=4, pady=4)
        self.execution_order_combo.bind("<<ComboboxSelected>>", lambda _e: self.on_execution_order_changed())
        ttk.Label(selector, text="Операция маршрута").grid(row=0, column=1, sticky="w", padx=4)
        self.execution_step_combo = ttk.Combobox(selector, textvariable=self.execution_step_var, state="readonly", width=30, values=[])
        self.execution_step_combo.grid(row=1, column=1, sticky="ew", padx=4, pady=4)
        self.execution_step_combo.bind("<<ComboboxSelected>>", lambda _e: self.update_operation_info())
        self.exec_info_var = tk.StringVar(value="Выберите заказ в статусе «В производстве».")
        ttk.Label(selector, textvariable=self.exec_info_var, wraplength=700).grid(row=2, column=0, columnspan=4, sticky="w", padx=4, pady=(4, 0))
        ttk.Label(selector, text="Годные, пар").grid(row=0, column=2, sticky="w", padx=4)
        ttk.Entry(selector, textvariable=self.exec_good_var, width=10).grid(row=1, column=2, sticky="w", padx=4, pady=4)
        ttk.Label(selector, text="Брак, пар").grid(row=0, column=3, sticky="w", padx=4)
        ttk.Entry(selector, textvariable=self.exec_defect_var, width=10).grid(row=1, column=3, sticky="w", padx=4, pady=4)
        ttk.Label(selector, text="Фактическое время, мин (необязательно)").grid(row=0, column=4, sticky="w", padx=4)
        ttk.Entry(selector, textvariable=self.exec_actual_var, width=15).grid(row=1, column=4, sticky="w", padx=4, pady=4)
        ttk.Label(selector, text="Примечание").grid(row=0, column=5, sticky="w", padx=4)
        ttk.Entry(selector, textvariable=self.exec_note_var, width=24).grid(row=1, column=5, sticky="ew", padx=4, pady=4)
        ttk.Button(selector, text="Зарегистрировать выполнение", command=self.register_operation).grid(row=1, column=6, padx=(10, 4), pady=4)
        for c in (0, 1, 5):
            selector.columnconfigure(c, weight=1)
        ttk.Label(tab, text="Технологический маршрут и накопленные результаты", style="Section.TLabel").pack(anchor="w", pady=(2, 5))
        frame = ttk.Frame(tab)
        frame.pack(fill="both", expand=True)
        self.execution_tree = self._tree(frame, [
            ("seq", "№", 40), ("operation", "Операция", 205), ("center", "Рабочий центр", 145),
            ("standard", "Норматив, мин/пар", 105), ("input", "Вход, пар", 80),
            ("processed", "Обработано", 85), ("good", "Годные", 70), ("defect", "Брак", 70),
            ("remaining", "Доступно к обработке", 130),
        ], height=13)
        ttk.Label(tab, text="На следующую операцию можно передать только годную продукцию предыдущей операции. Брак не поступает на следующий этап.", wraplength=1200).pack(anchor="w", pady=(8, 0))

    def on_execution_order_changed(self) -> None:
        order_id = self.execution_order_var.get()
        if order_id not in self.model.orders:
            self.execution_step_combo["values"] = []
            self.execution_step_var.set("")
            self.exec_info_var.set("Выберите заказ в статусе «В производстве».")
            self.execution_tree.delete(*self.execution_tree.get_children())
            return
        order = self.model.orders[order_id]
        names = [f"{i + 1}. {step['name']}" for i, step in enumerate(order["steps"])]
        self.execution_step_combo["values"] = names
        if self.execution_step_var.get() not in names:
            next_i = next((i for i, step in enumerate(order["steps"]) if self.model.step_available(order, i) > 0), 0)
            self.execution_step_var.set(names[next_i] if names else "")
        self.update_operation_info()
        self._refresh_execution_tree()

    def _current_execution_indices(self) -> tuple[str | None, int | None]:
        order_id = self.execution_order_var.get()
        order = self.model.orders.get(order_id)
        if not order:
            return None, None
        text = self.execution_step_var.get()
        idx = None
        for i, step in enumerate(order["steps"]):
            if text == f"{i + 1}. {step['name']}":
                idx = i
                break
        return order_id, idx

    def update_operation_info(self) -> None:
        order_id, index = self._current_execution_indices()
        if order_id is None or index is None:
            self.exec_info_var.set("Выберите заказ и операцию.")
            return
        order = self.model.orders[order_id]
        step = order["steps"][index]
        available = self.model.step_available(order, index)
        input_total = self.model.step_input(order, index)
        status_note = "Операция доступна" if order["status"] == "В производстве" else f"Статус заказа: {order['status']}"
        self.exec_info_var.set(
            f"{status_note}. Рабочий центр: {step['work_center']}; норматив: {step['minutes_per_unit']:.1f} мин/пар; "
            f"вход операции: {input_total} пар; уже обработано: {step['processed']}; сейчас доступно: {available} пар."
        )
        self.exec_good_var.set(str(available) if available > 0 else "0")
        self.exec_defect_var.set("0")

    def register_operation(self) -> None:
        order_id, index = self._current_execution_indices()
        if order_id is None or index is None:
            messagebox.showinfo("Операция", "Выберите производственный заказ и операцию.", parent=self.root)
            return
        try:
            good = int(self.exec_good_var.get().strip() or "0")
            defect = int(self.exec_defect_var.get().strip() or "0")
            actual_text = self.exec_actual_var.get().strip()
            actual = float(actual_text.replace(",", ".")) if actual_text else 0.0
            doc = self.model.register_operation(order_id, index, good, defect, actual, self.exec_note_var.get())
            self.refresh_all()
            self.execution_order_var.set(order_id)
            order = self.model.orders[order_id]
            # Переключиться на следующую операцию, где появился вход.
            next_index = next((i for i in range(len(order["steps"])) if self.model.step_available(order, i) > 0), index)
            self.execution_step_var.set(f"{next_index + 1}. {order['steps'][next_index]['name']}")
            self.on_execution_order_changed()
            self.status_var.set(f"Результат операции зарегистрирован. Документ {doc}.")
            if order["status"] == "Завершён":
                messagebox.showinfo("Заказ завершён", f"Заказ {order_id} завершён. Годный выпуск: {self.model.finished_good(order)} пар.\nБрак по операциям: {self.model.total_defects(order)} пар.", parent=self.root)
        except Exception as exc:
            self._message_error(exc)

    def _refresh_execution_tree(self) -> None:
        self.execution_tree.delete(*self.execution_tree.get_children())
        order = self.model.orders.get(self.execution_order_var.get())
        if not order:
            return
        for i, step in enumerate(order["steps"]):
            incoming = self.model.step_input(order, i)
            remaining = self.model.step_available(order, i)
            self.execution_tree.insert("", "end", values=(
                i + 1, step["name"], step["work_center"], f"{step['minutes_per_unit']:.1f}",
                incoming, step["processed"], step["good"], step["defect"], remaining,
            ))

    # ---------- technology ----------
    def _build_technology_tab(self) -> None:
        tab = self._tab("Технология и спецификации")
        ttk.Label(tab, text="Справочник изделий и маршрутов", style="Section.TLabel").pack(anchor="w", pady=(0, 8))
        subtabs = ttk.Notebook(tab)
        subtabs.pack(fill="both", expand=True)
        bomtab = ttk.Frame(subtabs, padding=8)
        routetab = ttk.Frame(subtabs, padding=8)
        center_tab = ttk.Frame(subtabs, padding=8)
        subtabs.add(bomtab, text="Спецификации материалов")
        subtabs.add(routetab, text="Технологические маршруты")
        subtabs.add(center_tab, text="Рабочие центры")
        bf = ttk.Frame(bomtab); bf.pack(fill="both", expand=True)
        self.tech_bom_tree = self._tree(bf, [
            ("product", "Изделие", 210), ("code", "Код материала", 110),
            ("material", "Материал", 210), ("qty", "Расход на пару", 105), ("unit", "Ед. изм.", 90),
        ], height=17)
        rf = ttk.Frame(routetab); rf.pack(fill="both", expand=True)
        self.route_tree = self._tree(rf, [
            ("product", "Изделие", 210), ("seq", "№", 45), ("code", "Код операции", 100),
            ("operation", "Операция", 210), ("center", "Рабочий центр", 160), ("mins", "Норматив, мин/пар", 120),
        ], height=17)
        cf = ttk.Frame(center_tab); cf.pack(fill="both", expand=True)
        self.centers_tree = self._tree(cf, [
            ("center", "Рабочий центр", 220), ("stations", "Рабочие места", 120),
            ("shift", "Длительность смены, мин", 180), ("capacity", "Мощность, нормо-мин/смена", 220),
        ], height=12)

    # ---------- reports / journal ----------
    def _build_reports_tab(self) -> None:
        tab = self._tab("Аналитика и журнал")
        subtabs = ttk.Notebook(tab)
        subtabs.pack(fill="both", expand=True)
        loadtab = ttk.Frame(subtabs, padding=8)
        perftab = ttk.Frame(subtabs, padding=8)
        journaltab = ttk.Frame(subtabs, padding=8)
        subtabs.add(loadtab, text="Загрузка рабочих центров")
        subtabs.add(perftab, text="Результаты операций")
        subtabs.add(journaltab, text="Журнал событий")
        ttk.Label(loadtab, text="Оценка загрузки рассчитывается по открытым заказам и нормативному времени. Это плановая оценка, а не диспетчерский график.", wraplength=1200).pack(anchor="w", pady=(0, 8))
        lf = ttk.Frame(loadtab); lf.pack(fill="both", expand=True)
        self.load_tree = self._tree(lf, [
            ("center", "Рабочий центр", 220), ("stations", "Рабочие места", 110),
            ("required", "Потребность, мин", 120), ("capacity", "Мощность смены, мин", 155),
            ("load", "Загрузка, %", 110), ("orders", "Операции в очереди", 140),
        ], height=12)
        ttk.Label(perftab, text="Фактическое время вводится при регистрации выполнения операции. Если время не введено, эффективность не рассчитывается.", wraplength=1200).pack(anchor="w", pady=(0, 8))
        pf = ttk.Frame(perftab); pf.pack(fill="both", expand=True)
        self.performance_tree = self._tree(pf, [
            ("order", "Заказ", 85), ("product", "Изделие", 175), ("operation", "Операция", 190),
            ("center", "Рабочий центр", 145), ("processed", "Обработано", 85),
            ("good", "Годные", 70), ("defect", "Брак", 70), ("standard", "Норматив, мин", 100),
            ("actual", "Факт, мин", 90), ("eff", "Эффективность, %", 115),
        ], height=13)
        upper = ttk.Frame(journaltab)
        upper.pack(fill="x", pady=(0, 7))
        ttk.Button(upper, text="Экспортировать журнал в CSV", command=self.export_ledger).pack(side="left")
        ttk.Label(upper, text="В журнале фиксируются поступления, резервы, запуск заказов и результаты операций.").pack(side="left", padx=12)
        jf = ttk.Frame(journaltab); jf.pack(fill="both", expand=True)
        self.ledger_tree = self._tree(jf, [
            ("time", "Дата и время", 135), ("operation", "Событие", 190),
            ("document", "Документ", 125), ("item", "Код объекта", 100), ("qty", "Количество", 85),
            ("source", "Откуда", 145), ("destination", "Куда", 160), ("details", "Подробности", 420),
        ], height=14)

    def export_ledger(self) -> None:
        path = filedialog.asksaveasfilename(parent=self.root, title="Сохранить журнал событий",
                                            defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                                            initialfile="production_ledger.csv")
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                fields = ["time", "operation", "document", "item", "qty", "source", "destination", "details"]
                writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore", delimiter=";")
                writer.writeheader()
                writer.writerows(self.model.ledger)
            self.status_var.set(f"Журнал экспортирован: {path}")
            messagebox.showinfo("Экспорт выполнен", f"Журнал сохранён в файл:\n{path}", parent=self.root)
        except Exception as exc:
            self._message_error(exc)

    # ---------- project save/load ----------
    def save_project(self) -> None:
        path = filedialog.asksaveasfilename(parent=self.root, title="Сохранить производственный проект",
                                            defaultextension=".json", filetypes=[("Проект производства", "*.json"), ("Все файлы", "*.*")],
                                            initialfile="production_project.json")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.model.to_dict(), f, ensure_ascii=False, indent=2)
            self.active_project_path = path
            self.status_var.set(f"Проект сохранён: {path}")
            messagebox.showinfo("Сохранение", f"Проект сохранён:\n{path}", parent=self.root)
        except Exception as exc:
            self._message_error(exc)

    def load_project(self) -> None:
        path = filedialog.askopenfilename(parent=self.root, title="Открыть производственный проект",
                                          filetypes=[("Проект производства", "*.json"), ("Все файлы", "*.*")])
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            test_model = ProductionModel()
            test_model.load_dict(data)
            self.model = test_model
            self.active_project_path = path
            self.selected_order_id = None
            self.refresh_all()
            self.status_var.set(f"Проект загружен: {path}")
            messagebox.showinfo("Загрузка", f"Проект загружен:\n{path}", parent=self.root)
        except Exception as exc:
            self._message_error(exc)

    def reset_project(self) -> None:
        if not messagebox.askyesno("Новый учебный сеанс", "Создать новый сеанс и удалить текущие несохранённые изменения?", parent=self.root):
            return
        self.model = ProductionModel()
        self.selected_order_id = None
        self.active_project_path = None
        self.refresh_all()
        self.status_var.set("Создан новый учебный сеанс. Начальные остатки восстановлены.")

    # ---------- refresh ----------
    def refresh_all(self) -> None:
        self._refresh_overview()
        self._refresh_orders()
        self._refresh_materials()
        self._refresh_technology()
        self._refresh_reports()
        # Keep selected execution order if still in the loaded project.
        ids = list(self.model.orders.keys())
        self.execution_order_combo["values"] = ids
        if self.execution_order_var.get() not in ids:
            candidate = self.selected_order_id if self.selected_order_id in ids else None
            if candidate is None:
                candidate = next((o["id"] for o in self.model.open_orders() if o["status"] == "В производстве"), "")
            self.execution_order_var.set(candidate or "")
        self.on_execution_order_changed()
        self.calculate_bom_safely()

    def calculate_bom_safely(self) -> None:
        try:
            self.calculate_bom()
        except Exception:
            pass

    def _refresh_overview(self) -> None:
        orders = list(self.model.orders.values())
        open_orders = [o for o in orders if o["status"] not in TERMINAL_STATUSES]
        in_production = [o for o in orders if o["status"] == "В производстве"]
        total_finished = sum(self.model.finished_stock.values())
        self.kpi_vars["open"].set(str(len(open_orders)))
        self.kpi_vars["production"].set(str(len(in_production)))
        self.kpi_vars["finished"].set(str(total_finished))
        self.kpi_vars["materials"].set(f"{self.model.material_value():,.0f}".replace(",", " "))
        completed = [o for o in orders if o["status"] == "Завершён"]
        if completed:
            yield_pct = sum(self.model.finished_good(o) for o in completed) / max(1, sum(o["qty"] for o in completed)) * 100
            self.kpi_vars["yield"].set(f"{yield_pct:.1f}")
        else:
            self.kpi_vars["yield"].set("—")
        self.overview_tree.delete(*self.overview_tree.get_children())
        sorted_orders = sorted(orders.values() if isinstance(orders, dict) else orders,
                               key=lambda o: (o["status"] in TERMINAL_STATUSES, PRIORITY_RANK.get(o["priority"], 9), o["due_date"], o["id"]))
        for o in sorted_orders:
            self.overview_tree.insert("", "end", values=(
                o["id"], PRODUCTS[o["product"]]["name"], o["qty"], self.model.finished_good(o),
                f"{self.model.order_progress(o):.1f}", o["priority"], o["due_date"], o["status"],
            ))

    def _refresh_orders(self) -> None:
        self.orders_tree.delete(*self.orders_tree.get_children())
        orders = sorted(self.model.orders.values(), key=lambda o: (o["status"] in TERMINAL_STATUSES,
                                                                   PRIORITY_RANK.get(o["priority"], 9), o["due_date"], o["id"]))
        for o in orders:
            reserved_qty = sum(o.get("material_reserved", {}).values())
            self.orders_tree.insert("", "end", values=(
                o["id"], o["customer"], PRODUCTS[o["product"]]["name"], o["qty"], reserved_qty,
                self.model.finished_good(o), o["priority"], o["due_date"], o["status"],
            ))
        if self.selected_order_id in self.model.orders:
            self._select_order_in_orders(self.selected_order_id)

    def _refresh_materials(self) -> None:
        self.material_tree.delete(*self.material_tree.get_children())
        for code, data in MATERIALS.items():
            stock = self.model.material_stock[code]
            reserved = self.model.material_reserved_total(code)
            available = stock - reserved
            self.material_tree.insert("", "end", values=(
                code, data["name"], data["unit"], stock, reserved, available, data["min_stock"],
                f"{data['unit_cost']:.2f}", f"{stock * data['unit_cost']:,.2f}".replace(",", " "),
            ))
        self.finished_tree_refresh_if_exists()

    def finished_tree_refresh_if_exists(self) -> None:
        # Ready-goods stock is also shown in the technology/report view's product list on refresh.
        return

    def _refresh_technology(self) -> None:
        self.tech_bom_tree.delete(*self.tech_bom_tree.get_children())
        self.route_tree.delete(*self.route_tree.get_children())
        self.centers_tree.delete(*self.centers_tree.get_children())
        for pcode, product in PRODUCTS.items():
            route = _route(product["variant"])
            for mcode, per in product["bom"].items():
                self.tech_bom_tree.insert("", "end", values=(product["name"], mcode,
                                                                MATERIALS[mcode]["name"], per, MATERIALS[mcode]["unit"]))
            for i, step in enumerate(route, 1):
                self.route_tree.insert("", "end", values=(product["name"], i, step["code"], step["name"],
                                                             step["work_center"], f"{step['minutes_per_unit']:.1f}"))
        for center, data in WORK_CENTERS.items():
            self.centers_tree.insert("", "end", values=(center, data["stations"], SHIFT_MINUTES,
                                                           data["stations"] * SHIFT_MINUTES))

    def _refresh_reports(self) -> None:
        self.load_tree.delete(*self.load_tree.get_children())
        for row in self.model.workcenter_load():
            self.load_tree.insert("", "end", values=(row["center"], row["stations"], row["required"],
                                                       row["capacity"], row["load_pct"], row["orders"]))
        self.performance_tree.delete(*self.performance_tree.get_children())
        for row in self.model.operation_performance():
            self.performance_tree.insert("", "end", values=(
                row["order"], row["product"], row["operation"], row["center"], row["processed"],
                row["good"], row["defect"], row["standard"], row["actual"],
                row["efficiency"] if row["efficiency"] is not None else "—",
            ))
        self.ledger_tree.delete(*self.ledger_tree.get_children())
        for row in reversed(self.model.ledger):
            self.ledger_tree.insert("", "end", values=(row["time"], row["operation"], row["document"],
                                                         row["item"], row["qty"], row["source"],
                                                         row["destination"], row["details"]))


def main() -> None:
    root = tk.Tk()
    ProductionApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
