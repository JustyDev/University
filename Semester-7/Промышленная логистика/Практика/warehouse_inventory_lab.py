"""Лабораторная работа: система складского учёта промышленного предприятия.

Запуск: python warehouse_inventory_lab.py
Требования: Python 3.10+ и Tkinter (обычно входит в стандартную поставку Python).

Это учебная модель складского учёта, а не система для реального предприятия.
Задания для студентов размещены в конце файла и в методических указаниях.
"""
from __future__ import annotations

from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Any


# ============================================================================
# СПРАВОЧНИК НОМЕНКЛАТУРЫ И НАЧАЛЬНЫЕ ОСТАТКИ
# ЗАДАНИЕ 1: добавьте новую позицию в ITEMS и задайте ей начальные остатки ниже.
# Объясните, как новые данные влияют на стоимость запасов и отчёт по дефициту.
# ============================================================================
ITEMS: dict[str, dict[str, Any]] = {
    "COMP-002": {"name":"Люверсы","unit":"шт.","min_stock":12,"target_stock":40,"unit_cost":14.0,"storage_zone":"Комплектующие"},
    "MAT-001": {"name": "Подошва PU", "unit": "пар", "min_stock": 45, "target_stock": 90, "unit_cost": 420.0, "storage_zone": "Материалы"},
    "MAT-002": {"name": "Стелька формованная", "unit": "пар", "min_stock": 50, "target_stock": 110, "unit_cost": 160.0, "storage_zone": "Материалы"},
    "MAT-003": {"name": "Кожаный верх", "unit": "компл.", "min_stock": 35, "target_stock": 60, "unit_cost": 1250.0, "storage_zone": "Материалы"},
    "COMP-001": {"name": "Шнурки", "unit": "пар", "min_stock": 50, "target_stock": 150, "unit_cost": 35.0, "storage_zone": "Комплектующие"},
    "PACK-001": {"name": "Коробка обувная", "unit": "шт.", "min_stock": 55, "target_stock": 100, "unit_cost": 55.0, "storage_zone": "Упаковка"},
    "FG-001": {"name": "Ботинки рабочие", "unit": "пар", "min_stock": 40, "target_stock": 70, "unit_cost": 2900.0, "storage_zone": "Готовая продукция"},
}

LOCATIONS: dict[str, dict[str, Any]] = {
    "A-01": {"zone": "Материалы", "capacity": 100, "distance_m": 24},
    "A-02": {"zone": "Материалы", "capacity": 100, "distance_m": 29},
    "B-01": {"zone": "Комплектующие", "capacity": 100, "distance_m": 16},
    "B-02": {"zone": "Комплектующие", "capacity": 100, "distance_m": 21},
    "C-01": {"zone": "Упаковка", "capacity": 100, "distance_m": 12},
    "C-02": {"zone": "Упаковка", "capacity": 100, "distance_m": 18},
    "D-01": {"zone": "Готовая продукция", "capacity": 100, "distance_m": 6},
}

INITIAL_STOCKS: dict[tuple[str, str], int] = {
    ("COMP-002","B-01"): 10,
    ("MAT-001", "A-01"): 30,
    ("MAT-001", "A-02"): 25,
    ("MAT-002", "A-01"): 10,
    ("MAT-002", "A-02"): 30,
    ("MAT-003", "A-01"): 12,
    ("MAT-003", "A-02"): 21,
    ("COMP-001", "B-01"): 45,
    ("COMP-001", "B-02"): 75,
    ("PACK-001", "C-01"): 25,
    ("PACK-001", "C-02"): 25,
    ("FG-001", "D-01"): 35,
}


class WarehouseModel:
    """Логика складского учёта без зависимости от графического интерфейса."""

    def __init__(self) -> None:
        self.stock: dict[tuple[str, str], int] = {key: 0 for key in INITIAL_STOCKS}
        # Нулевые комбинации тоже учитываются при обращении через stock.get().
        self.orders: dict[str, dict[str, Any]] = {}
        self.ledger: list[dict[str, Any]] = []
        self.next_order = 1001
        self.next_doc = 1
        self.opening_value = 0.0
        for (sku, loc), qty in INITIAL_STOCKS.items():
            self.stock[(sku, loc)] = qty
            self._log("Начальный остаток", f"ОС-{self.next_doc:04d}", sku, qty, "—", loc,
                      "Загрузка стартовых данных")
            self.next_doc += 1

    def _log(self, operation: str, document: str, sku: str, qty: int,
             source: str, destination: str, note: str = "") -> None:
        self.ledger.append({
            "time": datetime.now().strftime("%d.%m.%Y %H:%M:%S"),
            "operation": operation, "document": document, "sku": sku,
            "qty": qty, "source": source, "destination": destination, "note": note,
        })

    def document(self, prefix: str) -> str:
        value = f"{prefix}-{self.next_doc:04d}"
        self.next_doc += 1
        return value

    def total_stock(self, sku: str) -> int:
        return sum(qty for (item_sku, _loc), qty in self.stock.items() if item_sku == sku)

    def reserved_at(self, sku: str, loc: str) -> int:
        return sum(
            order["reserved_by_loc"].get(loc, 0)
            for order in self.orders.values()
            if order["sku"] == sku and order["status"] != "Отменён"
        )

    def reserved_total(self, sku: str) -> int:
        return sum(self.reserved_at(sku, loc) for loc in LOCATIONS)

    def available_at(self, sku: str, loc: str) -> int:
        return self.stock.get((sku, loc), 0) - self.reserved_at(sku, loc)

    def available_total(self, sku: str) -> int:
        return self.total_stock(sku) - self.reserved_total(sku)

    def location_load(self, loc: str) -> int:
        return sum(qty for (_sku, location), qty in self.stock.items() if location == loc)

    def location_free(self, loc: str) -> int:
        return LOCATIONS[loc]["capacity"] - self.location_load(loc)

    def inventory_value(self) -> float:
        return sum(self.total_stock(sku) * data["unit_cost"] for sku, data in ITEMS.items())

    # ЗАДАНИЕ 4. Внедрите контроль зон хранения в receive() и move().
    # Приход и перемещение должны запрещать размещение SKU вне ITEMS[sku]["storage_zone"].
    # Проверьте, что система отклоняет ошибочный адрес и не меняет остатки; не забудьте
    # учесть эту же логику при рекомендации ячейки в suggest_location().
    def receive(self, sku: str, qty: int, loc: str, document: str = "") -> str:
        if sku not in ITEMS:
            raise ValueError("Неизвестный код номенклатуры.")
        if qty <= 0:
            raise ValueError("Количество должно быть положительным целым числом.")
        if loc not in LOCATIONS:
            raise ValueError("Неизвестная ячейка хранения.")
        if LOCATIONS[loc]["zone"] != ITEMS[sku]["storage_zone"]:
            raise ValueError("Несовместимая зона хранения.")
        if qty > self.location_free(loc):
            raise ValueError(f"Недостаточно места в {loc}: свободно {self.location_free(loc)} {ITEMS[sku]['unit']} условных мест.")
        doc = document.strip() or self.document("ПРХ")
        self.stock[(sku, loc)] = self.stock.get((sku, loc), 0) + qty
        self._log("Приход", doc, sku, qty, "Поставщик", loc)
        return doc

    def move(self, sku: str, qty: int, source: str, destination: str) -> str:
        if sku not in ITEMS:
            raise ValueError("Неизвестный код номенклатуры.")
        if source == destination:
            raise ValueError("Ячейка-источник и ячейка назначения должны различаться.")
        if qty <= 0:
            raise ValueError("Количество должно быть положительным целым числом.")
        if qty > self.available_at(sku, source):
            raise ValueError(f"Для перемещения доступно только {self.available_at(sku, source)} {ITEMS[sku]['unit']} в ячейке {source}; зарезервированный запас перемещать нельзя.")
        if LOCATIONS[destination]["zone"] != ITEMS[sku]["storage_zone"]:
            raise ValueError("Несовместимая зона назначения.")
        if qty > self.location_free(destination):
            raise ValueError(f"В ячейке {destination} недостаточно свободной ёмкости.")
        self.stock[(sku, source)] = self.stock.get((sku, source), 0) - qty
        self.stock[(sku, destination)] = self.stock.get((sku, destination), 0) + qty
        doc = self.document("ПЕР")
        self._log("Перемещение", doc, sku, qty, source, destination)
        return doc

    def count_adjust(self, sku: str, loc: str, physical_qty: int) -> tuple[str, int]:
        if sku not in ITEMS or loc not in LOCATIONS:
            raise ValueError("Выберите корректную номенклатуру и ячейку.")
        if physical_qty < 0:
            raise ValueError("Фактический остаток не может быть отрицательным.")
        book_qty = self.stock.get((sku, loc), 0)
        reserved = self.reserved_at(sku, loc)
        if physical_qty < reserved:
            raise ValueError(f"В ячейке зарезервировано {reserved} {ITEMS[sku]['unit']}. Нельзя установить фактический остаток ниже резерва.")
        delta = physical_qty - book_qty
        if delta > self.location_free(loc):
            raise ValueError("Фактический остаток превышает ёмкость ячейки.")
        self.stock[(sku, loc)] = physical_qty
        doc = self.document("ИНВ")
        self._log("Инвентаризация", doc, sku, delta, loc, loc,
                  f"Учётный остаток {book_qty}; фактический остаток {physical_qty}; расхождение {delta:+d}")
        return doc, delta

    def create_order(self, customer: str, sku: str, qty: int) -> str:
        customer = customer.strip()
        if not customer:
            raise ValueError("Укажите заказчика.")
        if sku not in ITEMS:
            raise ValueError("Выберите номенклатуру.")
        if qty <= 0:
            raise ValueError("Количество в заказе должно быть положительным.")
        order_id = f"ЗК-{self.next_order}"
        self.next_order += 1
        self.orders[order_id] = {
            "id": order_id, "customer": customer, "sku": sku, "qty": qty,
            "shipped": 0, "reserved_by_loc": {}, "status": "Ожидает комплектации",
            "created": datetime.now().strftime("%d.%m.%Y %H:%M"),
        }
        self._log("Создание заказа", order_id, sku, qty, "Заказчик", "—", customer)
        return order_id

    def order_reserved(self, order: dict[str, Any]) -> int:
        return sum(order["reserved_by_loc"].values())

    def order_to_reserve(self, order: dict[str, Any]) -> int:
        return max(0, order["qty"] - order["shipped"] - self.order_reserved(order))

    def _update_order_status(self, order: dict[str, Any]) -> None:
        if order["status"] == "Отменён":
            return
        if order["shipped"] >= order["qty"]:
            order["status"] = "Выполнен"
        elif order["shipped"] > 0:
            order["status"] = "Частично отгружен"
        elif self.order_reserved(order) >= order["qty"]:
            order["status"] = "Полностью зарезервирован"
        elif self.order_reserved(order) > 0:
            order["status"] = "Частично зарезервирован"
        else:
            order["status"] = "Ожидает комплектации"

    def reserve(self, order_id: str, loc: str, qty: int) -> str:
        if order_id not in self.orders:
            raise ValueError("Заказ не найден.")
        order = self.orders[order_id]
        if order["status"] in ("Отменён", "Выполнен"):
            raise ValueError("Нельзя резервировать отменённый или завершённый заказ.")
        if qty <= 0:
            raise ValueError("Количество резерва должно быть положительным.")
        to_reserve = self.order_to_reserve(order)
        if qty > to_reserve:
            raise ValueError(f"В заказе осталось зарезервировать не более {to_reserve} {ITEMS[order['sku']]['unit']}.")
        available = self.available_at(order["sku"], loc)
        if qty > available:
            raise ValueError(f"В ячейке {loc} доступно только {available} {ITEMS[order['sku']]['unit']}.")
        order["reserved_by_loc"][loc] = order["reserved_by_loc"].get(loc, 0) + qty
        self._update_order_status(order)
        doc = self.document("РЕЗ")
        self._log("Резервирование", doc, order["sku"], qty, loc, order_id,
                  f"Заказчик: {order['customer']}")
        return doc

    # ЗАДАНИЕ 3. Измените стратегию комплектования в этой функции.
    # Сравните выбор ячеек по максимальному запасу с выбором по минимальному расстоянию
    # (LOCATIONS[loc]["distance_m"]); сравните число ячеек, дефицит и суммарный путь.
    def recommended_allocation(self, order_id: str, strategy="nearest") -> tuple[list[tuple[str, int]], int]:
        if order_id not in self.orders:
            raise ValueError("Заказ не найден.")
        order = self.orders[order_id]
        remaining = self.order_to_reserve(order)
        sku = order["sku"]
        bins = [(loc, self.available_at(sku, loc)) for loc in LOCATIONS]
        bins.sort(key=lambda pair: LOCATIONS[pair[0]]["distance_m"] if strategy == "nearest" else -pair[1])
        plan: list[tuple[str, int]] = []
        for loc, available in bins:
            if remaining <= 0:
                break
            take = min(available, remaining)
            if take > 0:
                plan.append((loc, take))
                remaining -= take
        return plan, remaining

    def apply_recommended_allocation(self, order_id: str) -> tuple[list[tuple[str, int]], int]:
        plan, shortage = self.recommended_allocation(order_id)
        for loc, qty in plan:
            self.reserve(order_id, loc, qty)
        return plan, shortage

    def ship_reserved(self, order_id: str) -> tuple[str, int]:
        if order_id not in self.orders:
            raise ValueError("Заказ не найден.")
        order = self.orders[order_id]
        if order["status"] == "Отменён":
            raise ValueError("Нельзя отгрузить отменённый заказ.")
        reserved = self.order_reserved(order)
        if reserved <= 0:
            raise ValueError("Сначала зарезервируйте товар для этого заказа.")
        total_shipped = reserved
        for loc, qty in list(order["reserved_by_loc"].items()):
            if qty:
                self.stock[(order["sku"], loc)] = self.stock.get((order["sku"], loc), 0) - qty
                doc = self.document("ОТГ")
                self._log("Отгрузка", doc, order["sku"], qty, loc, order_id,
                          f"Заказчик: {order['customer']}")
        order["reserved_by_loc"] = {}
        order["shipped"] += total_shipped
        self._update_order_status(order)
        return order_id, total_shipped

    def cancel_order(self, order_id: str) -> None:
        if order_id not in self.orders:
            raise ValueError("Заказ не найден.")
        order = self.orders[order_id]
        if order["shipped"] > 0:
            raise ValueError("Нельзя отменить заказ, по которому уже была отгрузка.")
        if order["status"] == "Отменён":
            raise ValueError("Заказ уже отменён.")
        order["reserved_by_loc"] = {}
        order["status"] = "Отменён"
        self._log("Отмена заказа", order_id, order["sku"], order["qty"], "—", "—", order["customer"])

    # ЗАДАНИЕ 6. Сравните стратегии размещения: best fit, first fit и largest free space.
    # Добавьте фильтр по storage_zone, затем проведите серию тестов с разным количеством.
    # Определите, какая стратегия лучше сохраняет свободные места под крупные поставки.
    def suggest_location(self, qty: int, sku: str, strategy="best") -> str | None:
        candidates = [loc for loc in LOCATIONS if self.location_free(loc) >= qty and LOCATIONS[loc]["zone"] == ITEMS[sku]["storage_zone"]]
        if not candidates:
            return None
        if strategy == "first": return candidates[0]
        if strategy == "largest": return max(candidates, key=self.location_free)
        return min(candidates, key=lambda loc: self.location_free(loc) - qty)

    # ЗАДАНИЕ 2. Измените min_stock и target_stock у нескольких позиций.
    # Объясните разницу между порогом дефицита и целевым уровнем пополнения;
    # проверьте, что расчёт учитывает резервы по незавершённым заказам.
    def replenishment_report(self) -> list[dict[str, Any]]:
        result = []
        for sku, data in ITEMS.items():
            available = self.available_total(sku)
            physical = self.total_stock(sku)
            if available < data["min_stock"]:
                result.append({
                    "sku": sku, "name": data["name"], "physical": physical,
                    "reserved": self.reserved_total(sku), "available": available,
                    "minimum": data["min_stock"],
                    "suggested": max(0, data["target_stock"] - available),
                    "value": physical * data["unit_cost"],
                })
        return sorted(result, key=lambda row: row["available"] - row["minimum"])

    # ЗАДАНИЕ 5. Проведите анализ чувствительности ABC-классификации.
    # Измените границы классов с 80/95% на 70/90% и сравните состав групп A, B и C.
    # Обоснуйте, какие позиции требуют наиболее строгого контроля и почему.
    def abc_analysis(self, a_limit=.70, b_limit=.90) -> list[dict[str, Any]]:
        rows = []
        for sku, data in ITEMS.items():
            value = self.total_stock(sku) * data["unit_cost"]
            rows.append({"sku": sku, "name": data["name"], "qty": self.total_stock(sku), "value": value})
        rows.sort(key=lambda row: row["value"], reverse=True)
        total_value = sum(row["value"] for row in rows) or 1.0
        cumulative = 0.0
        for row in rows:
            share = row["value"] / total_value
            cumulative += share
            row["share"] = share
            row["cumulative"] = cumulative
            row["class"] = "A" if cumulative - share < a_limit else ("B" if cumulative - share < b_limit else "C")
        return rows

    def order_metrics(self) -> tuple[int, int, float]:
        active = [o for o in self.orders.values() if o["status"] != "Отменён"]
        outstanding = sum(max(0, o["qty"] - o["shipped"]) for o in active)
        shipped = sum(o["shipped"] for o in active)
        ordered = sum(o["qty"] for o in active)
        fulfilment = (shipped / ordered * 100.0) if ordered else 100.0
        return len([o for o in active if o["status"] != "Выполнен"]), outstanding, fulfilment


class WarehouseApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Промышленная логистика — система складского учёта")
        self.geometry("1390x900")
        self.minsize(1120, 760)
        self.configure(bg="#EEF2F6")
        self.model = WarehouseModel()
        self._setup_style()
        self._build_header()
        self._build_tabs()
        self.refresh_all()

    def _setup_style(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TNotebook", background="#EEF2F6", borderwidth=0)
        style.configure("TNotebook.Tab", padding=(14, 8), font=("Segoe UI", 10))
        style.configure("Treeview", rowheight=25, font=("Segoe UI", 9), background="white", fieldbackground="white")
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))
        style.configure("TCombobox", padding=4)
        style.configure("TButton", padding=(9, 5), font=("Segoe UI", 9))

    def _build_header(self) -> None:
        header = tk.Frame(self, bg="#17283F", padx=22, pady=14)
        header.pack(fill="x")
        tk.Label(header, text="СИСТЕМА СКЛАДСКОГО УЧЁТА", bg="#17283F", fg="white",
                 font=("Segoe UI", 19, "bold")).pack(anchor="w")
        tk.Label(header, text="Приход · размещение · перемещение · резервирование · отгрузка · инвентаризация",
                 bg="#17283F", fg="#C9D7E6", font=("Segoe UI", 10)).pack(anchor="w", pady=(3, 0))

    def _build_tabs(self) -> None:
        outer = tk.Frame(self, bg="#EEF2F6", padx=14, pady=12)
        outer.pack(fill="both", expand=True)
        self.tabs = ttk.Notebook(outer)
        self.tabs.pack(fill="both", expand=True)
        self.overview_tab = tk.Frame(self.tabs, bg="#EEF2F6", padx=12, pady=12)
        self.ops_tab = tk.Frame(self.tabs, bg="#EEF2F6", padx=12, pady=12)
        self.orders_tab = tk.Frame(self.tabs, bg="#EEF2F6", padx=12, pady=12)
        self.stock_tab = tk.Frame(self.tabs, bg="#EEF2F6", padx=12, pady=12)
        self.analytics_tab = tk.Frame(self.tabs, bg="#EEF2F6", padx=12, pady=12)
        self.ledger_tab = tk.Frame(self.tabs, bg="#EEF2F6", padx=12, pady=12)
        self.tabs.add(self.overview_tab, text="Обзор склада")
        self.tabs.add(self.ops_tab, text="Складские операции")
        self.tabs.add(self.orders_tab, text="Заказы и резервы")
        self.tabs.add(self.stock_tab, text="Остатки")
        self.tabs.add(self.analytics_tab, text="Аналитика")
        self.tabs.add(self.ledger_tab, text="Журнал операций")
        self._build_overview()
        self._build_operations()
        self._build_orders()
        self._build_stock()
        self._build_analytics()
        self._build_ledger()

    def _panel(self, parent: tk.Widget, title: str, subtitle: str = "") -> tk.Frame:
        frame = tk.Frame(parent, bg="white", highlightthickness=1, highlightbackground="#DCE4EC")
        head = tk.Frame(frame, bg="white", padx=12, pady=9)
        head.pack(fill="x")
        tk.Label(head, text=title, bg="white", fg="#203047", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        if subtitle:
            tk.Label(head, text=subtitle, bg="white", fg="#6B7B8F", font=("Segoe UI", 8)).pack(anchor="w", pady=(2, 0))
        return frame

    def _kpi(self, parent: tk.Widget, title: str, color: str) -> tk.Label:
        card = tk.Frame(parent, bg="white", padx=13, pady=11, highlightthickness=1, highlightbackground="#DCE4EC")
        card.pack(side="left", fill="both", expand=True, padx=(0, 9))
        tk.Label(card, text=title, bg="white", fg="#6B7B8F", font=("Segoe UI", 8, "bold")).pack(anchor="w")
        value = tk.Label(card, text="—", bg="white", fg=color, font=("Segoe UI", 17, "bold"))
        value.pack(anchor="w", pady=(4, 0))
        return value

    def _tree(self, parent: tk.Widget, columns: list[tuple[str, str, int]], height: int = 12) -> ttk.Treeview:
        frame = tk.Frame(parent, bg="white")
        frame.pack(fill="both", expand=True, padx=9, pady=(0, 9))
        tree = ttk.Treeview(frame, columns=[c[0] for c in columns], show="headings", height=height)
        for key, title, width in columns:
            tree.heading(key, text=title)
            tree.column(key, width=width, minwidth=55, anchor="w" if key in ("name", "customer", "status", "note", "operation") else "center")
        yscroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        xscroll = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        tree.grid(row=0, column=0, sticky="nsew")
        yscroll.grid(row=0, column=1, sticky="ns")
        xscroll.grid(row=1, column=0, sticky="ew")
        frame.grid_rowconfigure(0, weight=1)
        frame.grid_columnconfigure(0, weight=1)
        return tree

    def _build_overview(self) -> None:
        kpis = tk.Frame(self.overview_tab, bg="#EEF2F6")
        kpis.pack(fill="x", pady=(0, 12))
        self.kpi_qty = self._kpi(kpis, "ФИЗИЧЕСКИЙ ОСТАТОК, ЕД.", "#3478C8")
        self.kpi_value = self._kpi(kpis, "СТОИМОСТЬ ЗАПАСОВ", "#1D8A83")
        self.kpi_low = self._kpi(kpis, "ПОЗИЦИИ НИЖЕ МИНИМУМА", "#D65A54")
        self.kpi_orders = self._kpi(kpis, "НЕЗАВЕРШЁННЫЕ ЗАКАЗЫ", "#E99A36")
        row = tk.Frame(self.overview_tab, bg="#EEF2F6")
        row.pack(fill="both", expand=True)
        left = self._panel(row, "Требуют внимания", "Запас сравнивается с нормативом по доступному, а не только физическому остатку")
        left.pack(side="left", fill="both", expand=True, padx=(0, 8))
        self.alert_tree = self._tree(left, [("sku", "Код", 90), ("name", "Номенклатура", 190),
                                           ("physical", "Физич.", 65), ("reserved", "Резерв", 65),
                                           ("available", "Доступно", 75), ("minimum", "Мин.", 55),
                                           ("suggested", "К пополнению", 100)], 14)
        self.alert_tree.tag_configure("critical", background="#FFF0EE")
        right = self._panel(row, "Загрузка ячеек", "Ёмкость условная: одна единица запаса занимает одно место")
        right.pack(side="left", fill="both", expand=True, padx=(8, 0))
        self.location_tree = self._tree(right, [("loc", "Ячейка", 80), ("zone", "Зона", 150),
                                                ("load", "Занято", 75), ("capacity", "Ёмкость", 75),
                                                ("free", "Свободно", 75), ("percent", "Загрузка", 85)], 14)

    def _sku_combo(self, parent: tk.Widget, variable: tk.StringVar, width: int = 32) -> ttk.Combobox:
        combo = ttk.Combobox(parent, textvariable=variable, values=self.sku_choices(), state="readonly", width=width)
        combo.pack(fill="x", pady=(3, 8))
        if self.sku_choices() and not variable.get():
            variable.set(self.sku_choices()[0])
        return combo

    def sku_choices(self) -> list[str]:
        return [f"{sku} — {data['name']}" for sku, data in ITEMS.items()]

    def sku_from(self, text: str) -> str:
        return text.split(" — ", 1)[0].strip()

    def _loc_combo(self, parent: tk.Widget, variable: tk.StringVar, width: int = 16) -> ttk.Combobox:
        combo = ttk.Combobox(parent, textvariable=variable, values=list(LOCATIONS), state="readonly", width=width)
        combo.pack(fill="x", pady=(3, 8))
        if LOCATIONS and not variable.get():
            variable.set(next(iter(LOCATIONS)))
        return combo

    def _field(self, parent: tk.Widget, label: str, variable: tk.StringVar, width: int = 22) -> None:
        tk.Label(parent, text=label, bg="white", fg="#536477", font=("Segoe UI", 9)).pack(anchor="w")
        tk.Entry(parent, textvariable=variable, width=width, relief="solid", bd=1,
                 highlightthickness=0, font=("Segoe UI", 10)).pack(fill="x", pady=(3, 8), ipady=3)

    def _build_operations(self) -> None:
        # Приход
        row1 = tk.Frame(self.ops_tab, bg="#EEF2F6")
        row1.pack(fill="x", pady=(0, 10))
        receipt = self._panel(row1, "1. Приход товара", "Увеличивает остаток и проверяет свободную ёмкость ячейки")
        receipt.pack(side="left", fill="both", expand=True, padx=(0, 8))
        rf = tk.Frame(receipt, bg="white", padx=12, pady=3)
        rf.pack(fill="both", expand=True)
        self.rc_sku = tk.StringVar(); self.rc_qty = tk.StringVar(value="10")
        self.rc_loc = tk.StringVar(value="A-01"); self.rc_doc = tk.StringVar(value="Поставка поставщика")
        tk.Label(rf, text="Номенклатура", bg="white", fg="#536477").pack(anchor="w")
        self._sku_combo(rf, self.rc_sku)
        self._field(rf, "Количество", self.rc_qty)
        tk.Label(rf, text="Ячейка размещения", bg="white", fg="#536477").pack(anchor="w")
        self._loc_combo(rf, self.rc_loc)
        self._field(rf, "Документ / поставщик", self.rc_doc)
        ttk.Button(rf, text="Провести приход", command=self.on_receive).pack(anchor="w", pady=(0, 10))
        ttk.Button(rf, text="Предложить ячейку", command=self.on_suggest_location).pack(anchor="w", pady=(0, 10))

        move = self._panel(row1, "2. Перемещение", "Перемещать можно только незарезервированный запас")
        move.pack(side="left", fill="both", expand=True, padx=8)
        mf = tk.Frame(move, bg="white", padx=12, pady=3)
        mf.pack(fill="both", expand=True)
        self.mv_sku = tk.StringVar(); self.mv_qty = tk.StringVar(value="5")
        self.mv_src = tk.StringVar(value="A-01"); self.mv_dst = tk.StringVar(value="A-02")
        tk.Label(mf, text="Номенклатура", bg="white", fg="#536477").pack(anchor="w")
        self._sku_combo(mf, self.mv_sku)
        self._field(mf, "Количество", self.mv_qty)
        tk.Label(mf, text="Из ячейки", bg="white", fg="#536477").pack(anchor="w")
        self._loc_combo(mf, self.mv_src)
        tk.Label(mf, text="В ячейку", bg="white", fg="#536477").pack(anchor="w")
        self._loc_combo(mf, self.mv_dst)
        ttk.Button(mf, text="Провести перемещение", command=self.on_move).pack(anchor="w", pady=(0, 10))

        count = self._panel(row1, "3. Инвентаризация", "Введите фактически пересчитанное количество в ячейке")
        count.pack(side="left", fill="both", expand=True, padx=(8, 0))
        cf = tk.Frame(count, bg="white", padx=12, pady=3)
        cf.pack(fill="both", expand=True)
        self.ct_sku = tk.StringVar(); self.ct_qty = tk.StringVar(value="0")
        self.ct_loc = tk.StringVar(value="A-01")
        tk.Label(cf, text="Номенклатура", bg="white", fg="#536477").pack(anchor="w")
        self._sku_combo(cf, self.ct_sku)
        tk.Label(cf, text="Ячейка", bg="white", fg="#536477").pack(anchor="w")
        self._loc_combo(cf, self.ct_loc)
        self._field(cf, "Фактический остаток", self.ct_qty)
        ttk.Button(cf, text="Сверить и скорректировать", command=self.on_count).pack(anchor="w", pady=(0, 10))
        self.count_note = tk.Label(cf, text="Учётное количество отображается во вкладке «Остатки». ",
                                   bg="white", fg="#6B7B8F", justify="left", wraplength=260)
        self.count_note.pack(anchor="w", pady=(6, 0))

        note = tk.Frame(self.ops_tab, bg="#E7EFF8", padx=12, pady=10)
        note.pack(fill="x")
        tk.Label(note, text="Правило учёта", bg="#E7EFF8", fg="#203047", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        tk.Label(note, text="Приход увеличивает физический остаток; резерв уменьшает доступный остаток, но не физический; отгрузка уменьшает и физический остаток, и резерв; инвентаризация фиксирует расхождение.",
                 bg="#E7EFF8", fg="#40566F", justify="left", wraplength=1180).pack(anchor="w", pady=(3, 0))

    def _build_orders(self) -> None:
        top = self._panel(self.orders_tab, "Создать заказ клиента", "Заказ сначала комплектуется резервом, затем отгружается")
        top.pack(fill="x", pady=(0, 10))
        form = tk.Frame(top, bg="white", padx=12, pady=5)
        form.pack(fill="x")
        self.od_customer = tk.StringVar(value="ООО Пример")
        self.od_sku = tk.StringVar(); self.od_qty = tk.StringVar(value="20")
        fields = tk.Frame(form, bg="white")
        fields.pack(side="left", fill="x", expand=True)
        a = tk.Frame(fields, bg="white"); a.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self._field(a, "Заказчик", self.od_customer)
        b = tk.Frame(fields, bg="white"); b.pack(side="left", fill="x", expand=True, padx=10)
        tk.Label(b, text="Номенклатура", bg="white", fg="#536477").pack(anchor="w")
        self._sku_combo(b, self.od_sku)
        c = tk.Frame(fields, bg="white"); c.pack(side="left", fill="x", expand=True, padx=10)
        self._field(c, "Количество заказа", self.od_qty)
        ttk.Button(form, text="＋ Создать заказ", command=self.on_create_order).pack(side="right", padx=(10, 2), pady=(8, 0))

        table_panel = self._panel(self.orders_tab, "Реестр заказов", "Выберите заказ в таблице, затем выполните резервирование или отгрузку")
        table_panel.pack(fill="both", expand=True, pady=(0, 10))
        self.order_tree = self._tree(table_panel, [("id", "Заказ", 100), ("customer", "Заказчик", 190),
                                                    ("sku", "Код", 90), ("name", "Номенклатура", 175),
                                                    ("qty", "Заказано", 75), ("reserved", "В резерве", 75),
                                                    ("shipped", "Отгружено", 75), ("outstanding", "Остаток к отгрузке", 100),
                                                    ("status", "Статус", 185)], 10)
        self.order_tree.bind("<<TreeviewSelect>>", self.on_order_select)

        controls = self._panel(self.orders_tab, "Комплектация выбранного заказа", "Можно резервировать вручную из одной ячейки или применить рекомендованный план")
        controls.pack(fill="x")
        cf = tk.Frame(controls, bg="white", padx=12, pady=7)
        cf.pack(fill="x")
        self.selected_order_label = tk.Label(cf, text="Заказ не выбран", bg="white", fg="#203047", font=("Segoe UI", 10, "bold"))
        self.selected_order_label.pack(anchor="w", pady=(0, 5))
        line = tk.Frame(cf, bg="white"); line.pack(fill="x")
        self.rs_loc = tk.StringVar(value="A-01"); self.rs_qty = tk.StringVar(value="10")
        tk.Label(line, text="Ячейка для резерва", bg="white", fg="#536477").pack(side="left", padx=(0, 6))
        ttk.Combobox(line, textvariable=self.rs_loc, values=list(LOCATIONS), state="readonly", width=10).pack(side="left", padx=(0, 14))
        tk.Label(line, text="Количество", bg="white", fg="#536477").pack(side="left", padx=(0, 6))
        tk.Entry(line, textvariable=self.rs_qty, width=8, relief="solid", bd=1).pack(side="left", padx=(0, 12), ipady=3)
        ttk.Button(line, text="Зарезервировать", command=self.on_reserve).pack(side="left", padx=(0, 7))
        ttk.Button(line, text="Рассчитать план", command=self.on_preview_plan).pack(side="left", padx=(0, 7))
        ttk.Button(line, text="Применить план", command=self.on_apply_plan).pack(side="left", padx=(0, 7))
        ttk.Button(line, text="Отгрузить резерв", command=self.on_ship).pack(side="left", padx=(0, 7))
        ttk.Button(line, text="Отменить заказ", command=self.on_cancel_order).pack(side="left")
        self.plan_note = tk.Label(cf, text="План комплектования появится здесь.", bg="white", fg="#536477", justify="left", wraplength=1200)
        self.plan_note.pack(anchor="w", pady=(7, 2))

    def _build_stock(self) -> None:
        top = tk.Frame(self.stock_tab, bg="#EEF2F6")
        top.pack(fill="x", pady=(0, 8))
        tk.Label(top, text="Остатки по номенклатуре и ячейкам", bg="#EEF2F6", fg="#203047", font=("Segoe UI", 12, "bold")).pack(side="left")
        self.stock_filter = tk.StringVar(value="Все позиции")
        filter_box = ttk.Combobox(top, textvariable=self.stock_filter, values=["Все позиции"] + self.sku_choices(), state="readonly", width=34)
        filter_box.pack(side="right")
        filter_box.bind("<<ComboboxSelected>>", lambda _e: self.refresh_stock_tree())
        panel = self._panel(self.stock_tab, "Ведомость остатков", "Доступно = физический остаток − зарезервированный остаток")
        panel.pack(fill="both", expand=True)
        self.stock_tree = self._tree(panel, [("sku", "Код", 90), ("name", "Номенклатура", 180),
                                             ("loc", "Ячейка", 75), ("onhand", "Физический", 85),
                                             ("reserved", "Резерв", 75), ("available", "Доступно", 75),
                                             ("minimum", "Мин. запас", 80), ("cost", "Цена за ед.", 90),
                                             ("value", "Стоимость позиции", 125)], 18)
        self.stock_tree.tag_configure("low", background="#FFF0EE")
        self.stock_tree.tag_configure("reserved", background="#FFF8E9")

    def _build_analytics(self) -> None:
        intro = tk.Frame(self.analytics_tab, bg="#E7EFF8", padx=12, pady=10)
        intro.pack(fill="x", pady=(0, 10))
        tk.Label(intro, text="Аналитика запасов", bg="#E7EFF8", fg="#203047", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        tk.Label(intro, text="ABC-классификация сортирует номенклатуру по стоимости фактического запаса. Рекомендация пополнения рассчитывается по доступному остатку и целевому уровню.",
                 bg="#E7EFF8", fg="#40566F", justify="left", wraplength=1200).pack(anchor="w", pady=(3, 0))
        row = tk.Frame(self.analytics_tab, bg="#EEF2F6")
        row.pack(fill="both", expand=True)
        left = self._panel(row, "ABC-анализ", "A ≈ первые 80% стоимости; B ≈ следующие 15%; C — оставшаяся часть")
        left.pack(side="left", fill="both", expand=True, padx=(0, 8))
        self.abc_tree = self._tree(left, [("sku", "Код", 85), ("name", "Номенклатура", 170),
                                          ("qty", "Остаток", 70), ("value", "Стоимость", 100),
                                          ("share", "Доля", 70), ("cumulative", "Накопл. доля", 100),
                                          ("class", "Класс", 60)], 16)
        self.abc_tree.tag_configure("A", background="#E8F4ED")
        self.abc_tree.tag_configure("B", background="#FFF8E9")
        self.abc_tree.tag_configure("C", background="#F2F4F7")
        right = self._panel(row, "Рекомендации пополнения", "Позиции, доступный запас которых ниже минимального норматива")
        right.pack(side="left", fill="both", expand=True, padx=(8, 0))
        self.replen_tree = self._tree(right, [("sku", "Код", 90), ("name", "Номенклатура", 175),
                                              ("available", "Доступно", 75), ("minimum", "Мин.", 55),
                                              ("suggested", "Заказать", 80), ("value", "Текущая стоимость", 115)], 16)
        footer = tk.Frame(self.analytics_tab, bg="#EEF2F6", pady=8)
        footer.pack(fill="x")
        self.analytics_note = tk.Label(footer, text="", bg="#EEF2F6", fg="#536477", font=("Segoe UI", 9))
        self.analytics_note.pack(anchor="w")

    def _build_ledger(self) -> None:
        panel = self._panel(self.ledger_tab, "Журнал складских операций", "Все проведённые действия записываются с документом, количеством и ячейками")
        panel.pack(fill="both", expand=True)
        self.ledger_tree = self._tree(panel, [("time", "Дата и время", 145), ("operation", "Операция", 145),
                                              ("document", "Документ", 115), ("sku", "Код", 90),
                                              ("qty", "Количество", 80), ("source", "Откуда", 90),
                                              ("destination", "Куда", 100), ("note", "Комментарий", 280)], 21)

    @staticmethod
    def positive_int(value: str, field: str = "Количество") -> int:
        try:
            result = int(value.strip())
        except (ValueError, AttributeError):
            raise ValueError(f"Поле «{field}» должно содержать целое число.")
        if result <= 0:
            raise ValueError(f"Поле «{field}» должно быть больше нуля.")
        return result

    @staticmethod
    def nonnegative_int(value: str, field: str = "Количество") -> int:
        try:
            result = int(value.strip())
        except (ValueError, AttributeError):
            raise ValueError(f"Поле «{field}» должно содержать целое число.")
        if result < 0:
            raise ValueError(f"Поле «{field}» не может быть отрицательным.")
        return result

    def selected_order_id(self) -> str | None:
        selected = self.order_tree.selection()
        if not selected:
            return None
        return self.order_tree.item(selected[0], "values")[0]

    def selected_order(self) -> dict[str, Any] | None:
        order_id = self.selected_order_id()
        return self.model.orders.get(order_id) if order_id else None

    def report_error(self, err: Exception) -> None:
        messagebox.showerror("Операция не выполнена", str(err), parent=self)

    def on_receive(self) -> None:
        try:
            sku = self.sku_from(self.rc_sku.get())
            qty = self.positive_int(self.rc_qty.get())
            doc = self.model.receive(sku, qty, self.rc_loc.get(), self.rc_doc.get())
            self.refresh_all()
            messagebox.showinfo("Приход проведён", f"Документ: {doc}\nПоступило: {qty} {ITEMS[sku]['unit']}.", parent=self)
        except Exception as exc:
            self.report_error(exc)

    def on_suggest_location(self) -> None:
        try:
            qty = self.positive_int(self.rc_qty.get())
            location = self.model.suggest_location(qty, self.sku_from(self.rc_sku.get()))
            if location is None:
                messagebox.showwarning("Нет свободной ячейки", "Ни одна ячейка не вмещает указанное количество.", parent=self)
                return
            self.rc_loc.set(location)
            messagebox.showinfo("Предложение системы", f"Рекомендуемая ячейка: {location}\nСвободно сейчас: {self.model.location_free(location)} ед.\nПосле размещения останется: {self.model.location_free(location) - qty} ед.", parent=self)
        except Exception as exc:
            self.report_error(exc)

    def on_move(self) -> None:
        try:
            doc = self.model.move(self.sku_from(self.mv_sku.get()), self.positive_int(self.mv_qty.get()),
                                  self.mv_src.get(), self.mv_dst.get())
            self.refresh_all()
            messagebox.showinfo("Перемещение проведено", f"Документ: {doc}", parent=self)
        except Exception as exc:
            self.report_error(exc)

    def on_count(self) -> None:
        try:
            sku = self.sku_from(self.ct_sku.get())
            loc = self.ct_loc.get()
            before = self.model.stock.get((sku, loc), 0)
            doc, delta = self.model.count_adjust(sku, loc, self.nonnegative_int(self.ct_qty.get(), "Фактический остаток"))
            self.count_note.configure(text=f"Документ {doc}: учётный остаток {before}, расхождение {delta:+d} ед.")
            self.refresh_all()
            messagebox.showinfo("Инвентаризация завершена", f"Документ: {doc}\nРасхождение: {delta:+d} ед.", parent=self)
        except Exception as exc:
            self.report_error(exc)

    def on_create_order(self) -> None:
        try:
            order_id = self.model.create_order(self.od_customer.get(), self.sku_from(self.od_sku.get()),
                                               self.positive_int(self.od_qty.get(), "Количество заказа"))
            self.refresh_all()
            for item in self.order_tree.get_children():
                if self.order_tree.item(item, "values")[0] == order_id:
                    self.order_tree.selection_set(item)
                    self.order_tree.focus(item)
                    self.order_tree.see(item)
                    break
            self.tabs.select(self.orders_tab)
            messagebox.showinfo("Заказ создан", f"Создан заказ {order_id}. Для его исполнения зарезервируйте товар и выполните отгрузку.", parent=self)
        except Exception as exc:
            self.report_error(exc)

    def on_order_select(self, _event: Any = None) -> None:
        order = self.selected_order()
        if not order:
            self.selected_order_label.configure(text="Заказ не выбран")
            return
        reserved = self.model.order_reserved(order)
        outstanding = order["qty"] - order["shipped"]
        self.selected_order_label.configure(
            text=f"{order['id']} · {order['customer']} · {order['sku']} — {ITEMS[order['sku']]['name']} · "
                 f"к отгрузке {outstanding} · зарезервировано {reserved} · доступно к резерву {self.model.order_to_reserve(order)}"
        )
        if self.model.order_to_reserve(order) > 0:
            self.rs_qty.set(str(min(self.model.order_to_reserve(order), 10)))
        self.plan_note.configure(text="План комплектования появится здесь.")

    def on_reserve(self) -> None:
        try:
            order_id = self.selected_order_id()
            if not order_id:
                raise ValueError("Сначала выберите заказ в таблице.")
            doc = self.model.reserve(order_id, self.rs_loc.get(), self.positive_int(self.rs_qty.get()))
            self.refresh_all(keep_order=order_id)
            messagebox.showinfo("Резерв создан", f"Документ: {doc}", parent=self)
        except Exception as exc:
            self.report_error(exc)

    def on_preview_plan(self) -> None:
        try:
            order_id = self.selected_order_id()
            if not order_id:
                raise ValueError("Сначала выберите заказ в таблице.")
            plan, shortage = self.model.recommended_allocation(order_id)
            order = self.model.orders[order_id]
            if not plan:
                plan_text = "Нет доступного запаса для резервирования."
            else:
                plan_text = "; ".join(f"{loc}: {qty} {ITEMS[order['sku']]['unit']}" for loc, qty in plan)
            if shortage:
                plan_text += f". Дефицит для полного резерва: {shortage} {ITEMS[order['sku']]['unit']}"
            else:
                plan_text += ". Весь остаток заказа можно зарезервировать."
            self.plan_note.configure(text="Рекомендуемый план: " + plan_text)
        except Exception as exc:
            self.report_error(exc)

    def on_apply_plan(self) -> None:
        try:
            order_id = self.selected_order_id()
            if not order_id:
                raise ValueError("Сначала выберите заказ в таблице.")
            plan, shortage = self.model.apply_recommended_allocation(order_id)
            self.refresh_all(keep_order=order_id)
            order = self.model.orders[order_id]
            details = "; ".join(f"{loc}: {qty}" for loc, qty in plan) or "нет доступного количества"
            if shortage:
                details += f"; дефицит: {shortage}"
            self.plan_note.configure(text="Резервирование по плану выполнено: " + details)
            messagebox.showinfo("Комплектация", "План применён: " + details, parent=self)
        except Exception as exc:
            self.report_error(exc)

    def on_ship(self) -> None:
        try:
            order_id = self.selected_order_id()
            if not order_id:
                raise ValueError("Сначала выберите заказ в таблице.")
            _order, qty = self.model.ship_reserved(order_id)
            self.refresh_all(keep_order=order_id)
            messagebox.showinfo("Отгрузка выполнена", f"Заказ {order_id}: отгружено {qty} ед.", parent=self)
        except Exception as exc:
            self.report_error(exc)

    def on_cancel_order(self) -> None:
        try:
            order_id = self.selected_order_id()
            if not order_id:
                raise ValueError("Сначала выберите заказ в таблице.")
            if not messagebox.askyesno("Подтвердите отмену", f"Отменить заказ {order_id} и освободить резерв?", parent=self):
                return
            self.model.cancel_order(order_id)
            self.refresh_all(keep_order=order_id)
        except Exception as exc:
            self.report_error(exc)

    def refresh_all(self, keep_order: str | None = None) -> None:
        total_qty = sum(self.model.stock.values())
        self.kpi_qty.configure(text=f"{total_qty:,}".replace(",", " "))
        self.kpi_value.configure(text=f"{self.model.inventory_value():,.0f} ₽".replace(",", " "))
        alerts = self.model.replenishment_report()
        self.kpi_low.configure(text=str(len(alerts)))
        unfinished, _outstanding, fulfilment = self.model.order_metrics()
        self.kpi_orders.configure(text=str(unfinished))
        self.alert_tree.delete(*self.alert_tree.get_children())
        for row in alerts:
            self.alert_tree.insert("", "end", values=(row["sku"], row["name"], row["physical"], row["reserved"],
                                                          row["available"], row["minimum"], row["suggested"]), tags=("critical",))
        self.location_tree.delete(*self.location_tree.get_children())
        for loc, data in LOCATIONS.items():
            load = self.model.location_load(loc)
            capacity = data["capacity"]
            percent = load / capacity * 100 if capacity else 0
            self.location_tree.insert("", "end", values=(loc, data["zone"], load, capacity, capacity - load, f"{percent:.0f}%"))
        self.refresh_stock_tree()
        self.refresh_orders_tree(keep_order)
        self.refresh_analytics()
        self.refresh_ledger()

    def refresh_stock_tree(self) -> None:
        if not hasattr(self, "stock_tree"):
            return
        self.stock_tree.delete(*self.stock_tree.get_children())
        selected_filter = self.stock_filter.get() if hasattr(self, "stock_filter") else "Все позиции"
        filter_sku = self.sku_from(selected_filter) if selected_filter != "Все позиции" else None
        for (sku, loc), qty in sorted(self.model.stock.items(), key=lambda p: (p[0][0], p[0][1])):
            if filter_sku and sku != filter_sku:
                continue
            data = ITEMS[sku]
            reserved = self.model.reserved_at(sku, loc)
            available = qty - reserved
            tags: tuple[str, ...] = ()
            if available <= 0 and qty > 0:
                tags = ("reserved",)
            if self.model.available_total(sku) < data["min_stock"]:
                tags = ("low",)
            self.stock_tree.insert("", "end", values=(sku, data["name"], loc, qty, reserved, available,
                                                          data["min_stock"], f"{data['unit_cost']:.2f}",
                                                          f"{qty * data['unit_cost']:.2f}"), tags=tags)

    def refresh_orders_tree(self, keep_order: str | None = None) -> None:
        if not hasattr(self, "order_tree"):
            return
        self.order_tree.delete(*self.order_tree.get_children())
        target = keep_order
        for oid, order in self.model.orders.items():
            reserved = self.model.order_reserved(order)
            outstanding = order["qty"] - order["shipped"]
            self.order_tree.insert("", "end", iid=oid, values=(oid, order["customer"], order["sku"], ITEMS[order["sku"]]["name"],
                                                                  order["qty"], reserved, order["shipped"], outstanding, order["status"]))
        if target and self.order_tree.exists(target):
            self.order_tree.selection_set(target)
            self.order_tree.focus(target)
            self.order_tree.see(target)
            self.on_order_select()
        elif self.order_tree.get_children():
            self.order_tree.selection_set(self.order_tree.get_children()[-1])
            self.on_order_select()
        else:
            self.selected_order_label.configure(text="Заказ не выбран")

    def refresh_analytics(self) -> None:
        self.abc_tree.delete(*self.abc_tree.get_children())
        for row in self.model.abc_analysis():
            self.abc_tree.insert("", "end", values=(row["sku"], row["name"], row["qty"],
                                                       f"{row['value']:,.0f}".replace(",", " "),
                                                       f"{row['share'] * 100:.1f}%", f"{row['cumulative'] * 100:.1f}%", row["class"]),
                                 tags=(row["class"],))
        self.replen_tree.delete(*self.replen_tree.get_children())
        for row in self.model.replenishment_report():
            self.replen_tree.insert("", "end", values=(row["sku"], row["name"], row["available"], row["minimum"],
                                                          row["suggested"], f"{row['value']:,.0f}".replace(",", " ")))
        unfinished, outstanding, fulfilment = self.model.order_metrics()
        self.analytics_note.configure(text=f"Незавершённых заказов: {unfinished} · Количество по невыполненным заказам: {outstanding} ед. · Доля отгруженного количества среди всех созданных неотменённых заказов: {fulfilment:.1f}%")
        difference = sum(abs(row["qty"]) for row in self.model.ledger if row["operation"] == "Инвентаризация")
        budget = sum(row["suggested"] * ITEMS[row["sku"]]["unit_cost"] for row in self.model.replenishment_report())
        self.analytics_note.configure(text=self.analytics_note.cget("text") + f" · Расхождение: {difference} ед. · Бюджет: {budget:.2f} руб.")
        # ЗАДАНИЕ 7. Добавьте две оценки для руководителя склада:
        # (а) суммарное абсолютное расхождение по инвентаризациям;
        # (б) бюджет пополнения = сумма (рекомендованное количество × цена единицы).
        # Выведите обе величины в analytics_note и поясните ограничения такой оценки.

    def refresh_ledger(self) -> None:
        self.ledger_tree.delete(*self.ledger_tree.get_children())
        for idx, row in enumerate(reversed(self.model.ledger)):
            self.ledger_tree.insert("", "end", values=(row["time"], row["operation"], row["document"], row["sku"],
                                                           f"{row['qty']:+d}" if row["operation"] == "Инвентаризация" else row["qty"],
                                                           row["source"], row["destination"], row["note"]))


def main() -> None:
    app = WarehouseApp()
    app.mainloop()


if __name__ == "__main__":
    main()
