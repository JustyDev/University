#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Учебная система производственного планирования и диспетчеризации.

Зависимости: Python 3.10+ и стандартная библиотека (tkinter).
Модель: пакетное производство обуви, рабочие центры с параллельными ресурсами,
технологические маршруты, правила диспетчеризации FIFO/SPT/EDD/CR/приоритет.
"""
from __future__ import annotations

import csv
import json
import math
import os
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
from dataclasses import dataclass, asdict
from typing import Any

SHIFT_MINUTES = 480
APP_TITLE = "Производственное планирование и диспетчеризация"

DEFAULT_WORK_CENTERS: dict[str, dict[str, Any]] = {
    "CUT": {"name": "Раскрой", "machines": 2, "efficiency": 0.95, "color": "#4C78A8"},
    "SEW": {"name": "Пошив", "machines": 3, "efficiency": 0.90, "color": "#F58518"},
    "LAST": {"name": "Затяжка", "machines": 2, "efficiency": 0.92, "color": "#54A24B"},
    "SOLE": {"name": "Крепление подошвы", "machines": 2, "efficiency": 0.94, "color": "#B279A2"},
    "QC": {"name": "Контроль и упаковка", "machines": 1, "efficiency": 0.98, "color": "#E45756"},
}

DEFAULT_ROUTES: dict[str, list[dict[str, Any]]] = {
    "Ботинки рабочие": [
        {"operation": "Раскрой деталей", "center": "CUT", "unit_min": 2.8, "setup_min": 18},
        {"operation": "Пошив заготовки", "center": "SEW", "unit_min": 6.2, "setup_min": 25},
        {"operation": "Формование и затяжка", "center": "LAST", "unit_min": 4.8, "setup_min": 18},
        {"operation": "Крепление подошвы", "center": "SOLE", "unit_min": 3.7, "setup_min": 14},
        {"operation": "Контроль и упаковка", "center": "QC", "unit_min": 1.8, "setup_min": 8},
    ],
    "Туфли повседневные": [
        {"operation": "Раскрой деталей", "center": "CUT", "unit_min": 2.2, "setup_min": 15},
        {"operation": "Пошив заготовки", "center": "SEW", "unit_min": 5.4, "setup_min": 22},
        {"operation": "Формование и затяжка", "center": "LAST", "unit_min": 3.9, "setup_min": 16},
        {"operation": "Крепление подошвы", "center": "SOLE", "unit_min": 3.2, "setup_min": 12},
        {"operation": "Контроль и упаковка", "center": "QC", "unit_min": 1.5, "setup_min": 7},
    ],
    "Сандалии": [
        {"operation": "Раскрой деталей", "center": "CUT", "unit_min": 1.8, "setup_min": 12},
        {"operation": "Сборка верха", "center": "SEW", "unit_min": 4.0, "setup_min": 18},
        {"operation": "Крепление подошвы", "center": "SOLE", "unit_min": 2.8, "setup_min": 10},
        {"operation": "Контроль и упаковка", "center": "QC", "unit_min": 1.2, "setup_min": 6},
    ],
}

DEFAULT_ORDERS = [
    # Исходная загрузка намеренно напряжённая: при сравнении правил
    # различаются горизонт, опоздания и взвешенная задержка заказов.
    {"id": "З-1001", "product": "Ботинки рабочие", "qty": 33, "release_day": 0, "due_day": 5, "priority": 1},
    {"id": "З-1002", "product": "Туфли повседневные", "qty": 88, "release_day": 0, "due_day": 5, "priority": 5},
    {"id": "З-1003", "product": "Сандалии", "qty": 86, "release_day": 0, "due_day": 6, "priority": 4},
    {"id": "З-1004", "product": "Ботинки рабочие", "qty": 77, "release_day": 0, "due_day": 3, "priority": 2},
]

RULES = {
    "FIFO": "FIFO — по очереди поступления",
    "SPT": "SPT — кратчайшая операция первой",
    "EDD": "EDD — ближайший срок выполнения",
    "CR": "CR — минимальный коэффициент критичности",
    "PRIORITY": "Приоритет — срочность заказа",
}

@dataclass
class ScheduledOperation:
    order_id: str
    product: str
    operation_index: int
    operation: str
    center_code: str
    center_name: str
    machine_no: int
    quantity: int
    start: float
    finish: float
    duration: float
    due: float
    priority: int
    rule: str

    @property
    def lateness(self) -> float:
        return max(0.0, self.finish - self.due)


def fmt_time(value: float) -> str:
    """Отображает накопленное рабочее время как номер смены и время в смене."""
    value = max(0.0, value)
    day = int(value // SHIFT_MINUTES) + 1
    minute = int(round(value % SHIFT_MINUTES))
    if minute >= SHIFT_MINUTES:
        day += 1
        minute = 0
    return f"Смена {day}, {minute // 60:02d}:{minute % 60:02d}"


def duration_text(minutes: float) -> str:
    hours = int(minutes // 60)
    mins = int(round(minutes % 60))
    if mins == 60:
        hours += 1
        mins = 0
    return f"{hours} ч {mins:02d} мин" if hours else f"{mins} мин"


class PlanningModel:
    def __init__(self):
        self.work_centers = json.loads(json.dumps(DEFAULT_WORK_CENTERS, ensure_ascii=False))
        self.routes = json.loads(json.dumps(DEFAULT_ROUTES, ensure_ascii=False))
        self.orders = json.loads(json.dumps(DEFAULT_ORDERS, ensure_ascii=False))
        self.schedule: list[ScheduledOperation] = []
        self.current_rule = "EDD"

    def validate(self) -> None:
        if not self.orders:
            raise ValueError("Добавьте хотя бы один производственный заказ.")
        seen = set()
        for order in self.orders:
            if order["id"] in seen:
                raise ValueError(f"Номер заказа {order['id']} повторяется.")
            seen.add(order["id"])
            if order["product"] not in self.routes:
                raise ValueError(f"Для изделия «{order['product']}» не задан маршрут.")
            if int(order["qty"]) <= 0:
                raise ValueError(f"Количество в заказе {order['id']} должно быть положительным.")
            if int(order["release_day"]) < 0 or int(order["due_day"]) < 1 or int(order["due_day"]) <= int(order["release_day"]):
                raise ValueError(f"Срок заказа {order['id']} должен быть позже смены запуска.")
            if int(order["priority"]) not in range(1, 6):
                raise ValueError(f"Приоритет заказа {order['id']} должен быть от 1 до 5.")
        for code, wc in self.work_centers.items():
            if int(wc["machines"]) < 1:
                raise ValueError(f"В рабочем центре «{wc['name']}» должна быть хотя бы одна единица оборудования.")
            if not 0.1 <= float(wc["efficiency"]) <= 1.0:
                raise ValueError(f"Коэффициент эффективности центра «{wc['name']}» должен быть в диапазоне 0,1–1,0.")
        for product, route in self.routes.items():
            if not route:
                raise ValueError(f"Маршрут изделия «{product}» не содержит операций.")
            for op in route:
                if op["center"] not in self.work_centers:
                    raise ValueError(f"Для операции «{op['operation']}» не найден рабочий центр.")
                if float(op["unit_min"]) <= 0 or float(op["setup_min"]) < 0:
                    raise ValueError(f"Проверьте нормы времени операции «{op['operation']}».")

    def _remaining_work(self, order: dict, from_index: int) -> float:
        total = 0.0
        route = self.routes[order["product"]]
        eff_by_center = self.work_centers
        for op in route[from_index:]:
            eff = float(eff_by_center[op["center"]]["efficiency"])
            total += (float(op["setup_min"]) + int(order["qty"]) * float(op["unit_min"])) / eff
        return max(total, 1.0)

    def _find_machine_slot(self, code: str, ready: float, duration: float, calendars: dict[str, list[list[tuple[float, float, str]]]]) -> tuple[float, int]:
        best_start = math.inf
        best_machine = 0
        for machine_index, intervals in enumerate(calendars[code]):
            candidate = ready
            for start, finish, _ in sorted(intervals, key=lambda item: item[0]):
                if candidate + duration <= start + 1e-9:
                    break
                if candidate < finish - 1e-9:
                    candidate = finish
            if candidate < best_start:
                best_start = candidate
                best_machine = machine_index
        return best_start, best_machine

    def build_schedule(self, rule: str = "EDD") -> list[ScheduledOperation]:
        if rule not in RULES:
            raise ValueError("Неизвестное правило диспетчеризации.")
        self.validate()
        calendars: dict[str, list[list[tuple[float, float, str]]]] = {
            code: [[] for _ in range(int(wc["machines"]))] for code, wc in self.work_centers.items()
        }
        order_by_id = {o["id"]: o for o in self.orders}
        pending: list[tuple[str, int]] = [
            (o["id"], idx)
            for o in self.orders
            for idx in range(len(self.routes[o["product"]]))
        ]
        finish_by_op: dict[tuple[str, int], float] = {}
        result: list[ScheduledOperation] = []

        while pending:
            candidates = []
            for order_id, idx in pending:
                order = order_by_id[order_id]
                route = self.routes[order["product"]]
                if idx > 0 and (order_id, idx - 1) not in finish_by_op:
                    continue
                ready = int(order["release_day"]) * SHIFT_MINUTES
                if idx > 0:
                    ready = max(ready, finish_by_op[(order_id, idx - 1)])
                op = route[idx]
                center = self.work_centers[op["center"]]
                duration = (float(op["setup_min"]) + int(order["qty"]) * float(op["unit_min"])) / float(center["efficiency"])
                start, machine_index = self._find_machine_slot(op["center"], ready, duration, calendars)
                candidates.append({
                    "order": order, "idx": idx, "op": op, "ready": ready,
                    "start": start, "machine": machine_index, "duration": duration,
                    "due": int(order["due_day"]) * SHIFT_MINUTES,
                })
            if not candidates:
                raise RuntimeError("Не удалось сформировать расписание: проверьте технологические маршруты.")

            earliest = min(c["start"] for c in candidates)
            simultaneous = [c for c in candidates if abs(c["start"] - earliest) < 1e-7]

            def dispatch_key(c: dict[str, Any]):
                order = c["order"]
                remaining = self._remaining_work(order, c["idx"])
                available_to_due = max(1.0, c["due"] - c["start"])
                cr = available_to_due / remaining
                common_tie = (int(order["priority"]), c["due"], int(order["release_day"]), order["id"], c["idx"])
                if rule == "FIFO":
                    return (int(order["release_day"]), order["id"], c["idx"], *common_tie[:1])
                if rule == "SPT":
                    return (c["duration"], *common_tie)
                if rule == "EDD":
                    return (c["due"], *common_tie)
                if rule == "CR":
                    return (cr, *common_tie)
                return (int(order["priority"]), c["due"], c["duration"], order["id"], c["idx"])

            chosen = min(simultaneous, key=dispatch_key)
            order = chosen["order"]
            op = chosen["op"]
            code = op["center"]
            start = chosen["start"]
            finish = start + chosen["duration"]
            machine_index = chosen["machine"]
            calendars[code][machine_index].append((start, finish, order["id"]))
            finish_by_op[(order["id"], chosen["idx"])] = finish
            result.append(ScheduledOperation(
                order_id=order["id"], product=order["product"],
                operation_index=chosen["idx"] + 1, operation=op["operation"],
                center_code=code, center_name=self.work_centers[code]["name"],
                machine_no=machine_index + 1, quantity=int(order["qty"]),
                start=start, finish=finish, duration=chosen["duration"],
                due=chosen["due"], priority=int(order["priority"]), rule=rule,
            ))
            pending.remove((order["id"], chosen["idx"]))

        self.schedule = sorted(result, key=lambda x: (x.start, x.center_code, x.machine_no, x.order_id))
        self.current_rule = rule
        return self.schedule

    def order_metrics(self) -> list[dict[str, Any]]:
        if not self.schedule:
            return []
        out = []
        by_order: dict[str, list[ScheduledOperation]] = {}
        for op in self.schedule:
            by_order.setdefault(op.order_id, []).append(op)
        for order in self.orders:
            ops = by_order.get(order["id"], [])
            if not ops:
                continue
            finish = max(op.finish for op in ops)
            due = int(order["due_day"]) * SHIFT_MINUTES
            tardiness = max(0.0, finish - due)
            out.append({
                "id": order["id"], "product": order["product"], "qty": int(order["qty"]),
                "finish": finish, "due": due, "tardiness": tardiness,
                "on_time": tardiness <= 1e-7,
                "priority": int(order["priority"]),
            })
        return out

    def metrics(self) -> dict[str, Any]:
        if not self.schedule:
            return {}
        makespan = max(op.finish for op in self.schedule)
        order_metrics = self.order_metrics()
        on_time = sum(1 for row in order_metrics if row["on_time"])
        total_orders = len(order_metrics)
        total_tardiness = sum(row["tardiness"] for row in order_metrics)
        weighted_tardiness = sum(row["tardiness"] * (6 - row["priority"]) for row in order_metrics)
        centers = {}
        for code, wc in self.work_centers.items():
            ops = [op for op in self.schedule if op.center_code == code]
            workload = sum(op.duration for op in ops)
            capacity = makespan * int(wc["machines"])
            centers[code] = {
                "name": wc["name"], "machines": int(wc["machines"]),
                "workload": workload,
                "utilization": (100.0 * workload / capacity) if capacity > 0 else 0.0,
                "operations": len(ops),
            }
        return {
            "makespan": makespan, "orders": total_orders,
            "on_time": on_time, "on_time_pct": (100 * on_time / total_orders) if total_orders else 0,
            "total_tardiness": total_tardiness,
            "weighted_tardiness": weighted_tardiness,
            "centers": centers,
        }

    def compare_rules(self) -> list[dict[str, Any]]:
        # Сравнение не должно незаметно заменять текущий план на последний тестовый.
        original_orders = self.orders
        original_schedule = self.schedule
        original_rule = self.current_rule
        rows = []
        try:
            for key in RULES:
                self.build_schedule(key)
                m = self.metrics()
                rows.append({
                    "rule": key, "name": RULES[key], "makespan": m["makespan"],
                    "on_time_pct": m["on_time_pct"], "tardiness": m["total_tardiness"],
                    "weighted_tardiness": m["weighted_tardiness"],
                })
        finally:
            self.orders = original_orders
            self.schedule = original_schedule
            self.current_rule = original_rule
        return rows

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": 1, "orders": self.orders,
            "work_centers": self.work_centers,
            "routes": self.routes,
            "current_rule": self.current_rule,
        }

    def load_dict(self, data: dict[str, Any]) -> None:
        self.orders = data.get("orders", json.loads(json.dumps(DEFAULT_ORDERS, ensure_ascii=False)))
        self.work_centers = data.get("work_centers", json.loads(json.dumps(DEFAULT_WORK_CENTERS, ensure_ascii=False)))
        self.routes = data.get("routes", json.loads(json.dumps(DEFAULT_ROUTES, ensure_ascii=False)))
        self.current_rule = data.get("current_rule", "EDD")
        self.schedule = []
        self.validate()


class ProductionPlanningApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1420x900")
        self.minsize(1180, 760)
        self.model = PlanningModel()
        self._configure_style()
        self._build_menu()
        self._build_header()
        self._build_tabs()
        self.refresh_all()
        self.plan_schedule(show_message=False)

    def _configure_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background="#F4F6F8")
        style.configure("Card.TFrame", background="#FFFFFF", relief="flat")
        style.configure("TLabel", background="#F4F6F8", foreground="#233142", font=("Segoe UI", 10))
        style.configure("Title.TLabel", font=("Segoe UI", 18, "bold"), foreground="#172B4D", background="#F4F6F8")
        style.configure("Subtitle.TLabel", font=("Segoe UI", 9), foreground="#64748B", background="#F4F6F8")
        style.configure("Metric.TLabel", font=("Segoe UI", 17, "bold"), foreground="#17324D", background="#FFFFFF")
        style.configure("MetricCaption.TLabel", font=("Segoe UI", 9), foreground="#64748B", background="#FFFFFF")
        style.configure("TButton", font=("Segoe UI", 9), padding=(9, 6))
        style.configure("Accent.TButton", background="#1D6FA5", foreground="white", font=("Segoe UI", 9, "bold"))
        style.map("Accent.TButton", background=[("active", "#155B88")])
        style.configure("Treeview", font=("Segoe UI", 9), rowheight=27, background="white", fieldbackground="white")
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"), background="#E8EDF2", foreground="#233142")
        style.configure("TNotebook", background="#F4F6F8", borderwidth=0)
        style.configure("TNotebook.Tab", padding=(14, 8), font=("Segoe UI", 9, "bold"))

    def _build_menu(self):
        menu = tk.Menu(self)
        file_menu = tk.Menu(menu, tearoff=False)
        file_menu.add_command(label="Новый проект", command=self.new_project)
        file_menu.add_command(label="Открыть проект…", command=self.open_project)
        file_menu.add_command(label="Сохранить проект…", command=self.save_project)
        file_menu.add_separator()
        file_menu.add_command(label="Экспорт расписания CSV…", command=self.export_csv)
        file_menu.add_separator()
        file_menu.add_command(label="Выход", command=self.destroy)
        menu.add_cascade(label="Файл", menu=file_menu)
        help_menu = tk.Menu(menu, tearoff=False)
        help_menu.add_command(label="О программе", command=self.about)
        help_menu.add_command(label="Правила диспетчеризации", command=self.show_rules)
        menu.add_cascade(label="Справка", menu=help_menu)
        self.config(menu=menu)

    def _build_header(self):
        frame = ttk.Frame(self, padding=(18, 12, 18, 8))
        frame.pack(fill="x")
        left = ttk.Frame(frame)
        left.pack(side="left", fill="x", expand=True)
        ttk.Label(left, text="Производственное планирование и диспетчеризация", style="Title.TLabel").pack(anchor="w")
        ttk.Label(left, text="Учебная модель обувного предприятия · планирование операций · загрузка рабочих центров · сроки заказов", style="Subtitle.TLabel").pack(anchor="w", pady=(3, 0))
        self.header_status = ttk.Label(frame, text="План не рассчитан", style="Subtitle.TLabel")
        self.header_status.pack(side="right", padx=(10, 0))

    def _build_tabs(self):
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self.tab_orders = ttk.Frame(self.nb, padding=12)
        self.tab_resources = ttk.Frame(self.nb, padding=12)
        self.tab_routes = ttk.Frame(self.nb, padding=12)
        self.tab_plan = ttk.Frame(self.nb, padding=12)
        self.tab_dispatch = ttk.Frame(self.nb, padding=12)
        self.tab_analytics = ttk.Frame(self.nb, padding=12)
        self.nb.add(self.tab_orders, text="Заказы")
        self.nb.add(self.tab_resources, text="Рабочие центры")
        self.nb.add(self.tab_routes, text="Маршруты")
        self.nb.add(self.tab_plan, text="План и диаграмма Ганта")
        self.nb.add(self.tab_dispatch, text="Диспетчеризация")
        self.nb.add(self.tab_analytics, text="Аналитика")
        self._build_orders_tab()
        self._build_resources_tab()
        self._build_routes_tab()
        self._build_plan_tab()
        self._build_dispatch_tab()
        self._build_analytics_tab()

    def _tree(self, parent, columns, headings, widths, height=12):
        wrap = ttk.Frame(parent)
        wrap.pack(fill="both", expand=True)
        tree = ttk.Treeview(wrap, columns=columns, show="headings", height=height)
        for col, heading, width in zip(columns, headings, widths):
            tree.heading(col, text=heading)
            tree.column(col, width=width, anchor="center" if col not in ("product", "operation", "center_name", "name") else "w")
        vs = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview)
        hs = ttk.Scrollbar(wrap, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vs.grid(row=0, column=1, sticky="ns")
        hs.grid(row=1, column=0, sticky="ew")
        wrap.rowconfigure(0, weight=1)
        wrap.columnconfigure(0, weight=1)
        return tree

    def _build_orders_tab(self):
        top = ttk.Frame(self.tab_orders)
        top.pack(fill="x", pady=(0, 10))
        ttk.Label(top, text="Портфель производственных заказов", font=("Segoe UI", 13, "bold")).pack(side="left")
        for label, command in [("Добавить заказ", self.add_order), ("Изменить", self.edit_order), ("Удалить", self.delete_order), ("Пересчитать план", self.recalculate)]:
            ttk.Button(top, text=label, command=command, style="Accent.TButton" if label == "Добавить заказ" else "TButton").pack(side="right", padx=(6, 0))
        ttk.Label(self.tab_orders, text="Приоритет 1 — самый высокий, 5 — самый низкий. Срок задаётся номером рабочей смены; одна смена соответствует 480 рабочим минутам.", style="Subtitle.TLabel", wraplength=1200).pack(anchor="w", pady=(0, 8))
        self.orders_tree = self._tree(self.tab_orders, ("id", "product", "qty", "release", "due", "priority"),
            ("Заказ", "Изделие", "Количество, пар", "Запуск с (смена)", "Срок (смена)", "Приоритет"), (100, 260, 110, 130, 110, 90), 16)
        self.orders_tree.bind("<Double-1>", lambda _e: self.edit_order())

    def _build_resources_tab(self):
        ttk.Label(self.tab_resources, text="Рабочие центры и производственные мощности", font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(0, 8))
        ttk.Label(self.tab_resources, text="Количество оборудования задаёт число параллельно выполняемых операций. Коэффициент эффективности корректирует нормативную длительность: чем ниже значение, тем дольше операция.", style="Subtitle.TLabel", wraplength=1200).pack(anchor="w", pady=(0, 10))
        self.resources_tree = self._tree(self.tab_resources, ("code", "name", "machines", "efficiency", "color"),
            ("Код", "Рабочий центр", "Единиц оборудования", "Эффективность", "Цвет диаграммы"), (100, 320, 180, 160, 180), 10)
        buttons = ttk.Frame(self.tab_resources)
        buttons.pack(fill="x", pady=10)
        ttk.Button(buttons, text="Изменить выбранный центр", command=self.edit_resource, style="Accent.TButton").pack(side="left")
        ttk.Button(buttons, text="Вернуть исходные параметры", command=self.reset_resources).pack(side="left", padx=8)
        ttk.Label(self.tab_resources, text="Примечание: упрощённая модель использует накопленное рабочее время. Межсменные перерывы, календарные выходные и переналадка между конкретными парами изделий отдельно не моделируются.", style="Subtitle.TLabel", wraplength=1200).pack(anchor="w", pady=(6, 0))

    def _build_routes_tab(self):
        ttk.Label(self.tab_routes, text="Технологические маршруты изделий", font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(0, 8))
        ttk.Label(self.tab_routes, text="Маршрут задаёт последовательность операций. Следующая операция по заказу может начаться только после завершения предыдущей.", style="Subtitle.TLabel").pack(anchor="w", pady=(0, 10))
        selector = ttk.Frame(self.tab_routes)
        selector.pack(fill="x", pady=(0, 8))
        ttk.Label(selector, text="Изделие:").pack(side="left")
        self.route_product = tk.StringVar(value=list(self.model.routes)[0])
        self.route_combo = ttk.Combobox(selector, textvariable=self.route_product, state="readonly", values=list(self.model.routes), width=35)
        self.route_combo.pack(side="left", padx=8)
        self.route_combo.bind("<<ComboboxSelected>>", lambda _e: self.refresh_routes())
        self.routes_tree = self._tree(self.tab_routes, ("n", "operation", "center", "unit", "setup", "formula"),
            ("№", "Технологическая операция", "Рабочий центр", "Минут на пару", "Подготовка, мин", "Формула длительности"), (55, 280, 220, 120, 130, 240), 12)
        ttk.Label(self.tab_routes, text="Длительность операции = (время подготовки + количество изделий × норма времени на единицу) / эффективность рабочего центра.", font=("Segoe UI", 10, "bold"), wraplength=1200).pack(anchor="w", pady=10)

    def _build_plan_tab(self):
        toolbar = ttk.Frame(self.tab_plan)
        toolbar.pack(fill="x", pady=(0, 8))
        ttk.Label(toolbar, text="Правило диспетчеризации:").pack(side="left")
        self.rule_var = tk.StringVar(value="EDD")
        self.rule_combo = ttk.Combobox(toolbar, textvariable=self.rule_var, state="readonly", width=13, values=list(RULES))
        self.rule_combo.pack(side="left", padx=8)
        ttk.Button(toolbar, text="Построить расписание", command=self.recalculate, style="Accent.TButton").pack(side="left", padx=4)
        ttk.Button(toolbar, text="Сравнить правила", command=self.compare_rules).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Экспорт CSV", command=self.export_csv).pack(side="right")
        self.plan_summary = ttk.Label(self.tab_plan, text="", font=("Segoe UI", 10, "bold"))
        self.plan_summary.pack(anchor="w", pady=(0, 8))
        gantt_frame = ttk.LabelFrame(self.tab_plan, text="Диаграмма Ганта: операции по рабочим центрам", padding=8)
        gantt_frame.pack(fill="both", expand=True)
        self.gantt = tk.Canvas(gantt_frame, background="white", height=340, highlightthickness=0)
        yscroll = ttk.Scrollbar(gantt_frame, orient="vertical", command=self.gantt.yview)
        xscroll = ttk.Scrollbar(gantt_frame, orient="horizontal", command=self.gantt.xview)
        self.gantt.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        self.gantt.grid(row=0, column=0, sticky="nsew")
        yscroll.grid(row=0, column=1, sticky="ns")
        xscroll.grid(row=1, column=0, sticky="ew")
        gantt_frame.rowconfigure(0, weight=1)
        gantt_frame.columnconfigure(0, weight=1)
        legend = ttk.Frame(self.tab_plan)
        legend.pack(fill="x", pady=(8, 0))
        ttk.Label(legend, text="Каждая полоса — операция отдельного заказа. Цвет соответствует рабочему центру; подпись содержит номер заказа и номер оборудования.", style="Subtitle.TLabel", wraplength=1200).pack(anchor="w")

    def _build_dispatch_tab(self):
        top = ttk.Frame(self.tab_dispatch)
        top.pack(fill="x", pady=(0, 8))
        ttk.Label(top, text="Оперативный список диспетчера", font=("Segoe UI", 13, "bold")).pack(side="left")
        ttk.Button(top, text="Повысить приоритет заказа", command=lambda: self.change_selected_priority(-1)).pack(side="right", padx=4)
        ttk.Button(top, text="Понизить приоритет заказа", command=lambda: self.change_selected_priority(1)).pack(side="right", padx=4)
        ttk.Button(top, text="Перепланировать", command=self.recalculate, style="Accent.TButton").pack(side="right", padx=4)
        ttk.Label(self.tab_dispatch, text="Выберите операцию и измените приоритет соответствующего заказа. После изменения пересчитайте расписание, чтобы увидеть влияние управленческого решения.", style="Subtitle.TLabel", wraplength=1200).pack(anchor="w", pady=(0, 8))
        self.dispatch_tree = self._tree(self.tab_dispatch,
            ("start", "order", "operation", "center", "machine", "qty", "duration", "finish", "due", "priority"),
            ("Начало", "Заказ", "Операция", "Рабочий центр", "Оборудование", "Кол-во", "Длительность", "Окончание", "Срок", "Приоритет"),
            (145, 90, 220, 190, 100, 75, 110, 145, 145, 90), 17)

    def _build_analytics_tab(self):
        ttk.Label(self.tab_analytics, text="Показатели производственного плана", font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(0, 10))
        cards = ttk.Frame(self.tab_analytics)
        cards.pack(fill="x", pady=(0, 12))
        self.metric_vars = {}
        metrics = [("makespan", "Длительность плана"), ("on_time", "Заказы в срок"), ("tardiness", "Суммарное опоздание"), ("weighted", "Взвешенное опоздание")]
        for i, (key, caption) in enumerate(metrics):
            card = ttk.Frame(cards, style="Card.TFrame", padding=12)
            card.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 8, 0))
            cards.columnconfigure(i, weight=1)
            var = tk.StringVar(value="—")
            self.metric_vars[key] = var
            ttk.Label(card, textvariable=var, style="Metric.TLabel").pack(anchor="w")
            ttk.Label(card, text=caption, style="MetricCaption.TLabel").pack(anchor="w", pady=(4, 0))
        ttk.Label(self.tab_analytics, text="Загрузка рабочих центров", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(4, 6))
        self.analytics_tree = self._tree(self.tab_analytics, ("center", "machines", "operations", "workload", "util"),
            ("Рабочий центр", "Оборудование", "Операций", "Суммарная занятость", "Загрузка, %"), (280, 130, 110, 200, 140), 9)
        ttk.Label(self.tab_analytics, text="Загрузка рассчитывается как отношение суммарной длительности назначенных операций к доступному фонду времени рабочего центра за горизонт расписания. Это расчётный показатель учебной модели, а не OEE.", style="Subtitle.TLabel", wraplength=1200).pack(anchor="w", pady=10)
        ttk.Button(self.tab_analytics, text="Обновить показатели", command=self.refresh_analytics).pack(anchor="w")

    def refresh_all(self):
        self.refresh_orders()
        self.refresh_resources()
        self.refresh_routes()
        self.refresh_dispatch()
        self.refresh_analytics()
        self.draw_gantt()

    def refresh_orders(self):
        self.orders_tree.delete(*self.orders_tree.get_children())
        for o in self.model.orders:
            self.orders_tree.insert("", "end", iid=o["id"], values=(o["id"], o["product"], o["qty"], int(o["release_day"])+1, o["due_day"], o["priority"]))

    def refresh_resources(self):
        self.resources_tree.delete(*self.resources_tree.get_children())
        for code, wc in self.model.work_centers.items():
            self.resources_tree.insert("", "end", iid=code, values=(code, wc["name"], wc["machines"], f"{float(wc['efficiency']):.0%}", wc["color"]))

    def refresh_routes(self):
        if not hasattr(self, "routes_tree"):
            return
        self.routes_tree.delete(*self.routes_tree.get_children())
        product = self.route_product.get()
        if product not in self.model.routes:
            return
        for i, op in enumerate(self.model.routes[product], 1):
            center = self.model.work_centers[op["center"]]
            formula = f"({op['setup_min']} + Q × {op['unit_min']}) / {float(center['efficiency']):.0%}"
            self.routes_tree.insert("", "end", values=(i, op["operation"], center["name"], op["unit_min"], op["setup_min"], formula))

    def refresh_dispatch(self):
        if not hasattr(self, "dispatch_tree"):
            return
        self.dispatch_tree.delete(*self.dispatch_tree.get_children())
        for i, op in enumerate(self.model.schedule):
            iid = f"{op.order_id}_{op.operation_index}"
            due_text = fmt_time(op.due)
            self.dispatch_tree.insert("", "end", iid=iid, values=(fmt_time(op.start), op.order_id, op.operation, op.center_name,
                f"№ {op.machine_no}", op.quantity, duration_text(op.duration), fmt_time(op.finish), due_text, op.priority))

    def refresh_analytics(self):
        if not hasattr(self, "analytics_tree"):
            return
        self.analytics_tree.delete(*self.analytics_tree.get_children())
        if not self.model.schedule:
            for v in self.metric_vars.values():
                v.set("—")
            return
        m = self.model.metrics()
        self.metric_vars["makespan"].set(duration_text(m["makespan"]))
        self.metric_vars["on_time"].set(f"{m['on_time']} / {m['orders']} ({m['on_time_pct']:.0f}%)")
        self.metric_vars["tardiness"].set(duration_text(m["total_tardiness"]))
        self.metric_vars["weighted"].set(f"{m['weighted_tardiness']:.0f} мин·вес")
        for code, c in m["centers"].items():
            self.analytics_tree.insert("", "end", values=(c["name"], c["machines"], c["operations"], duration_text(c["workload"]), f"{c['utilization']:.1f}"))

    def draw_gantt(self):
        if not hasattr(self, "gantt"):
            return
        canvas = self.gantt
        canvas.delete("all")
        if not self.model.schedule:
            canvas.create_text(20, 20, anchor="nw", text="Сначала постройте производственное расписание.", fill="#64748B", font=("Segoe UI", 11))
            canvas.configure(scrollregion=(0, 0, 900, 300))
            return
        m = self.model.metrics()
        max_time = max(op.finish for op in self.model.schedule)
        scale = max(0.65, min(1.8, 1050 / max(max_time, 1)))
        left, top = 190, 32
        row_h, machine_h, gap = 50, 18, 5
        total_h = top + sum(int(wc["machines"]) * (machine_h + gap) + 22 for wc in self.model.work_centers.values()) + 30
        total_w = left + max_time * scale + 100
        canvas.configure(scrollregion=(0, 0, max(1150, total_w), max(360, total_h)))
        # Вертикальная шкала времени с границами рабочих смен.
        for minute in range(0, int(max_time // SHIFT_MINUTES + 2) * SHIFT_MINUTES, 60):
            x = left + minute * scale
            canvas.create_line(x, top - 18, x, total_h - 20, fill="#E8EDF2", dash=(2, 3))
            if minute % SHIFT_MINUTES == 0:
                label = f"Смена {minute // SHIFT_MINUTES + 1}"
            else:
                label = f"{(minute % SHIFT_MINUTES)//60:02d}:00"
            canvas.create_text(x + 2, 10, anchor="nw", text=label, fill="#64748B", font=("Segoe UI", 8))
        y = top
        for code, wc in self.model.work_centers.items():
            center_ops = [op for op in self.model.schedule if op.center_code == code]
            canvas.create_text(8, y + 4, anchor="nw", text=wc["name"], fill="#233142", font=("Segoe UI", 9, "bold"))
            for machine in range(1, int(wc["machines"]) + 1):
                yy = y + (machine - 1) * (machine_h + gap)
                canvas.create_text(left - 10, yy + 3, anchor="ne", text=f"Р{machine}", fill="#64748B", font=("Segoe UI", 8))
                for op in [a for a in center_ops if a.machine_no == machine]:
                    x1 = left + op.start * scale
                    x2 = left + op.finish * scale
                    color = wc["color"]
                    canvas.create_rectangle(x1, yy, max(x1 + 3, x2), yy + machine_h, fill=color, outline="")
                    label = f"{op.order_id} · {op.operation}"
                    if x2 - x1 > 78:
                        canvas.create_text(x1 + 4, yy + machine_h / 2, anchor="w", text=label, fill="white", font=("Segoe UI", 7, "bold"))
                    canvas.create_rectangle(x1, yy, max(x1 + 3, x2), yy + machine_h, outline="#263238", width=0.5)
            y += int(wc["machines"]) * (machine_h + gap) + 22
        self.header_status.configure(text=f"Правило: {self.model.current_rule} · {len(self.model.schedule)} операций")
        self.plan_summary.configure(text=f"Горизонт расписания: {duration_text(max_time)} ({fmt_time(max_time)})   |   Выполнено планирование: {len(self.model.schedule)} операций по {len(self.model.orders)} заказам")

    def plan_schedule(self, show_message=True):
        try:
            self.model.build_schedule(self.rule_var.get() if hasattr(self, "rule_var") else self.model.current_rule)
            self.refresh_dispatch()
            self.refresh_analytics()
            self.draw_gantt()
            if show_message:
                messagebox.showinfo("Планирование завершено", f"Построено расписание: {len(self.model.schedule)} операций.\nГоризонт: {duration_text(self.model.metrics()['makespan'])}.")
        except Exception as exc:
            messagebox.showerror("Ошибка планирования", str(exc))

    def recalculate(self):
        self.plan_schedule(show_message=True)

    def _selected_order(self):
        sel = self.orders_tree.selection()
        if not sel:
            return None
        return next((o for o in self.model.orders if o["id"] == sel[0]), None)

    def add_order(self):
        dlg = OrderDialog(self, self.model.routes.keys())
        self.wait_window(dlg)
        if dlg.result:
            try:
                if any(o["id"] == dlg.result["id"] for o in self.model.orders):
                    raise ValueError("Заказ с таким номером уже существует.")
                self.model.orders.append(dlg.result)
                self.refresh_orders()
                self.plan_schedule(show_message=False)
            except Exception as exc:
                messagebox.showerror("Не удалось добавить заказ", str(exc))

    def edit_order(self):
        order = self._selected_order()
        if not order:
            messagebox.showwarning("Выбор заказа", "Сначала выберите заказ в таблице.")
            return
        dlg = OrderDialog(self, self.model.routes.keys(), order)
        self.wait_window(dlg)
        if dlg.result:
            order.update(dlg.result)
            self.refresh_orders()
            self.plan_schedule(show_message=False)

    def delete_order(self):
        order = self._selected_order()
        if not order:
            messagebox.showwarning("Выбор заказа", "Сначала выберите заказ в таблице.")
            return
        if messagebox.askyesno("Удаление заказа", f"Удалить заказ {order['id']}?"):
            self.model.orders.remove(order)
            self.model.schedule = []
            self.refresh_all()
            if self.model.orders:
                self.plan_schedule(show_message=False)

    def edit_resource(self):
        selected = self.resources_tree.selection()
        if not selected:
            messagebox.showwarning("Выбор рабочего центра", "Выберите рабочий центр.")
            return
        code = selected[0]
        wc = self.model.work_centers[code]
        dlg = ResourceDialog(self, wc)
        self.wait_window(dlg)
        if dlg.result:
            wc.update(dlg.result)
            try:
                self.model.validate()
                self.refresh_resources()
                self.refresh_routes()
                self.plan_schedule(show_message=False)
            except Exception as exc:
                messagebox.showerror("Ошибка параметров", str(exc))

    def reset_resources(self):
        if messagebox.askyesno("Исходные параметры", "Вернуть количество оборудования и эффективность к исходным значениям?"):
            for code, values in DEFAULT_WORK_CENTERS.items():
                self.model.work_centers[code].update({"machines": values["machines"], "efficiency": values["efficiency"]})
            self.refresh_resources()
            self.refresh_routes()
            self.plan_schedule(show_message=False)

    def change_selected_priority(self, delta: int):
        sel = self.dispatch_tree.selection()
        if not sel:
            messagebox.showwarning("Выбор операции", "Выберите операцию в списке диспетчеризации.")
            return
        vals = self.dispatch_tree.item(sel[0], "values")
        order_id = vals[1]
        order = next((o for o in self.model.orders if o["id"] == order_id), None)
        if not order:
            return
        order["priority"] = max(1, min(5, int(order["priority"]) + delta))
        self.refresh_orders()
        messagebox.showinfo("Приоритет изменён", f"Для заказа {order_id} установлен приоритет {order['priority']}.\nПерепланируйте производство, чтобы пересчитать расписание.")

    def compare_rules(self):
        try:
            rows = self.model.compare_rules()
            win = tk.Toplevel(self)
            win.title("Сравнение правил диспетчеризации")
            win.geometry("900x360")
            ttk.Label(win, text="Сравнение расписаний при неизменных заказах и ресурсах", font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=12, pady=12)
            tree = self._tree(win, ("rule", "makespan", "on_time", "tardiness", "weighted"),
                ("Правило", "Горизонт", "Заказов в срок, %", "Суммарное опоздание", "Взвешенное опоздание"), (300, 140, 140, 150, 170), 8)
            for row in rows:
                tree.insert("", "end", values=(row["name"], duration_text(row["makespan"]), f"{row['on_time_pct']:.1f}", duration_text(row["tardiness"]), f"{row['weighted_tardiness']:.0f}"))
            ttk.Label(win, text="Меньший горизонт не всегда означает лучшее выполнение сроков. Сравнивайте несколько показателей одновременно.", wraplength=850).pack(anchor="w", padx=12, pady=10)
        except Exception as exc:
            messagebox.showerror("Ошибка сравнения", str(exc))

    def new_project(self):
        if not messagebox.askyesno("Новый проект", "Заменить текущие заказы и параметры исходными данными?"):
            return
        self.model = PlanningModel()
        self.refresh_all()
        self.plan_schedule(show_message=False)

    def save_project(self):
        path = filedialog.asksaveasfilename(title="Сохранить проект", defaultextension=".json", filetypes=[("Проект планирования", "*.json")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.model.to_dict(), f, ensure_ascii=False, indent=2)
            messagebox.showinfo("Проект сохранён", f"Файл сохранён:\n{path}")
        except Exception as exc:
            messagebox.showerror("Ошибка сохранения", str(exc))

    def open_project(self):
        path = filedialog.askopenfilename(title="Открыть проект", filetypes=[("Проект планирования", "*.json"), ("Все файлы", "*.*")])
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            candidate = PlanningModel()
            candidate.load_dict(data)
            self.model = candidate
            self.route_combo.configure(values=list(self.model.routes))
            self.route_product.set(list(self.model.routes)[0])
            self.rule_var.set(self.model.current_rule)
            self.refresh_all()
            if self.model.orders:
                self.plan_schedule(show_message=False)
            messagebox.showinfo("Проект открыт", f"Загружено заказов: {len(self.model.orders)}")
        except Exception as exc:
            messagebox.showerror("Ошибка открытия", str(exc))

    def export_csv(self):
        if not self.model.schedule:
            messagebox.showwarning("Нет расписания", "Сначала постройте расписание.")
            return
        path = filedialog.asksaveasfilename(title="Экспорт расписания", defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f, delimiter=";")
                writer.writerow(["Заказ", "Изделие", "Операция №", "Операция", "Рабочий центр", "Оборудование", "Количество", "Начало, рабочие минуты", "Окончание, рабочие минуты", "Длительность, мин", "Срок, рабочие минуты", "Приоритет"])
                for op in self.model.schedule:
                    writer.writerow([op.order_id, op.product, op.operation_index, op.operation, op.center_name, op.machine_no, op.quantity,
                                     round(op.start, 2), round(op.finish, 2), round(op.duration, 2), round(op.due, 2), op.priority])
            messagebox.showinfo("Экспорт завершён", f"Расписание сохранено:\n{path}")
        except Exception as exc:
            messagebox.showerror("Ошибка экспорта", str(exc))

    def show_rules(self):
        text = (
            "FIFO — First In, First Out: в первую очередь выбирается заказ, поступивший раньше.\n\n"
            "SPT — Shortest Processing Time: сначала назначается самая короткая из доступных операций.\n\n"
            "EDD — Earliest Due Date: приоритет получает заказ с наиболее ранним сроком завершения.\n\n"
            "CR — Critical Ratio: рассчитывается отношение оставшегося времени до срока к оставшейся трудоёмкости заказа; меньшее значение означает более критичный заказ.\n\n"
            "Приоритет: значение 1 считается наиболее срочным, 5 — наименее срочным.\n\n"
            "Правило применяется к операциям, которые уже готовы к запуску по технологической последовательности и могут начать работу в ближайший доступный момент."
        )
        messagebox.showinfo("Правила диспетчеризации", text)

    def about(self):
        messagebox.showinfo("О программе", "Учебная система производственного планирования и диспетчеризации.\n\nМодель демонстрирует построение расписаний для нескольких заказов, последовательных технологических операций и параллельных рабочих центров.\n\nНе предназначена для оперативного управления реальным предприятием без адаптации календарей, нормативов и ограничений.")


class OrderDialog(tk.Toplevel):
    def __init__(self, parent, products, order=None):
        super().__init__(parent)
        self.title("Производственный заказ" if order else "Новый производственный заказ")
        self.resizable(False, False)
        self.result = None
        self.transient(parent)
        self.grab_set()
        self.vars = {
            "id": tk.StringVar(value=order["id"] if order else self._next_id(parent)),
            "product": tk.StringVar(value=order["product"] if order else list(products)[0]),
            "qty": tk.StringVar(value=str(order["qty"] if order else 20)),
            "release_day": tk.StringVar(value=str(int(order["release_day"])+1 if order else 1)),
            "due_day": tk.StringVar(value=str(order["due_day"] if order else 3)),
            "priority": tk.StringVar(value=str(order["priority"] if order else 3)),
        }
        frame = ttk.Frame(self, padding=16)
        frame.pack(fill="both", expand=True)
        fields = [("Номер заказа", "id"), ("Изделие", "product"), ("Количество, пар", "qty"), ("Запуск с (смена)", "release_day"), ("Срок выполнения (смена)", "due_day"), ("Приоритет (1–5)", "priority")]
        for r, (label, key) in enumerate(fields):
            ttk.Label(frame, text=label).grid(row=r, column=0, sticky="w", pady=5, padx=(0, 12))
            if key == "product":
                widget = ttk.Combobox(frame, textvariable=self.vars[key], state="readonly", values=list(products), width=32)
            else:
                widget = ttk.Entry(frame, textvariable=self.vars[key], width=35)
                if key == "id" and order:
                    widget.configure(state="readonly")
            widget.grid(row=r, column=1, sticky="ew", pady=5)
        buttons = ttk.Frame(frame)
        buttons.grid(row=len(fields), column=0, columnspan=2, sticky="e", pady=(14, 0))
        ttk.Button(buttons, text="Отмена", command=self.destroy).pack(side="right", padx=4)
        ttk.Button(buttons, text="Сохранить", command=self.save, style="Accent.TButton").pack(side="right")
        self.bind("<Return>", lambda _e: self.save())

    @staticmethod
    def _next_id(parent):
        nums = []
        for order in parent.model.orders:
            try:
                nums.append(int(order["id"].split("-")[-1]))
            except (ValueError, IndexError):
                pass
        return f"З-{max(nums, default=1000)+1}"

    def save(self):
        try:
            data = {
                "id": self.vars["id"].get().strip(),
                "product": self.vars["product"].get(),
                "qty": int(self.vars["qty"].get()),
                "release_day": int(self.vars["release_day"].get()) - 1,
                "due_day": int(self.vars["due_day"].get()),
                "priority": int(self.vars["priority"].get()),
            }
            if not data["id"] or data["qty"] <= 0 or data["release_day"] < 0 or data["due_day"] < 1 or data["priority"] not in range(1, 6):
                raise ValueError("Проверьте номер, количество, смену запуска, срок и приоритет.")
            self.result = data
            self.destroy()
        except ValueError as exc:
            messagebox.showerror("Некорректные данные", str(exc), parent=self)


class ResourceDialog(tk.Toplevel):
    def __init__(self, parent, resource):
        super().__init__(parent)
        self.title(f"Параметры: {resource['name']}")
        self.resizable(False, False)
        self.result = None
        self.transient(parent)
        self.grab_set()
        frame = ttk.Frame(self, padding=16)
        frame.pack(fill="both", expand=True)
        self.machines = tk.StringVar(value=str(resource["machines"]))
        self.efficiency = tk.StringVar(value=str(float(resource["efficiency"])))
        ttk.Label(frame, text="Количество единиц оборудования").grid(row=0, column=0, sticky="w", pady=6, padx=(0, 12))
        ttk.Entry(frame, textvariable=self.machines, width=18).grid(row=0, column=1, pady=6)
        ttk.Label(frame, text="Коэффициент эффективности (0,1–1,0)").grid(row=1, column=0, sticky="w", pady=6, padx=(0, 12))
        ttk.Entry(frame, textvariable=self.efficiency, width=18).grid(row=1, column=1, pady=6)
        ttk.Label(frame, text="Например, 0.90 означает выполнение нормы на 90%.", style="Subtitle.TLabel").grid(row=2, column=0, columnspan=2, sticky="w", pady=4)
        buttons = ttk.Frame(frame)
        buttons.grid(row=3, column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(buttons, text="Отмена", command=self.destroy).pack(side="right", padx=4)
        ttk.Button(buttons, text="Применить", command=self.save, style="Accent.TButton").pack(side="right")

    def save(self):
        try:
            machines = int(self.machines.get())
            efficiency = float(self.efficiency.get().replace(",", "."))
            if machines < 1 or not 0.1 <= efficiency <= 1.0:
                raise ValueError("Оборудование должно быть не менее 1, эффективность — от 0,1 до 1,0.")
            self.result = {"machines": machines, "efficiency": efficiency}
            self.destroy()
        except ValueError as exc:
            messagebox.showerror("Некорректные параметры", str(exc), parent=self)


if __name__ == "__main__":
    app = ProductionPlanningApp()
    app.mainloop()
