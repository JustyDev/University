# -*- coding: utf-8 -*-
"""Студенческая версия учебной системы управления качеством продукции.

Выполните шесть заданий, заменив отмеченные заглушки расчётной логикой.
До заполнения заданий отдельные показатели будут отображаться как нулевые
или неопределённые. Python 3.10+, только стандартная библиотека.
"""
from __future__ import annotations

import csv
import json
import math
import os
import tkinter as tk
from datetime import date, datetime
from tkinter import filedialog, messagebox, ttk
from typing import Any

APP_TITLE = "QMS — система управления качеством продукции"
APP_VERSION = "1.0"

PRODUCTS = [
    "Ботинки рабочие КР-01",
    "Полуботинки повседневные ПБ-02",
    "Обувь ортопедическая ОР-03",
]
OPERATIONS = [
    "Раскрой материалов",
    "Пошив заготовки",
    "Формование и затяжка",
    "Крепление подошвы",
    "Финишная отделка",
    "Упаковка",
]

DEFECT_CATALOG: dict[str, dict[str, Any]] = {
    "D01": {"name": "Пропуск стежка", "operation": "Пошив заготовки", "severity": "Значительный", "weight": 3, "cost": 180},
    "D02": {"name": "Повреждение материала", "operation": "Раскрой материалов", "severity": "Критический", "weight": 5, "cost": 950},
    "D03": {"name": "Перекос подошвы", "operation": "Крепление подошвы", "severity": "Критический", "weight": 5, "cost": 1100},
    "D04": {"name": "Отклонение размеров", "operation": "Формование и затяжка", "severity": "Значительный", "weight": 3, "cost": 420},
    "D05": {"name": "Следы клея", "operation": "Крепление подошвы", "severity": "Незначительный", "weight": 1, "cost": 90},
    "D06": {"name": "Неравномерная окраска", "operation": "Финишная отделка", "severity": "Незначительный", "weight": 1, "cost": 130},
    "D07": {"name": "Дефект упаковки", "operation": "Упаковка", "severity": "Незначительный", "weight": 1, "cost": 45},
    "D08": {"name": "Неровный срез детали", "operation": "Раскрой материалов", "severity": "Значительный", "weight": 3, "cost": 260},
}


def make_seed_records() -> list[dict[str, Any]]:
    """Набор демонстрационных записей за условные рабочие дни."""
    raw = [
        ("2026-10-20", "ЗК-241", 0, 50, 4, {"D02": 2, "D08": 2}, "Иванова", "Повреждения при раскрое"),
        ("2026-10-20", "ЗК-241", 1, 50, 5, {"D01": 4, "D04": 1}, "Петров", "Проверить натяжение нити"),
        ("2026-10-21", "ЗК-242", 3, 50, 3, {"D03": 2, "D05": 2}, "Иванова", "Повторная настройка пресса"),
        ("2026-10-21", "ЗК-242", 4, 40, 2, {"D06": 2}, "Сидорова", "Локальные дефекты отделки"),
        ("2026-10-22", "ЗК-243", 0, 50, 3, {"D02": 1, "D08": 2}, "Петров", "Состояние режущего инструмента"),
        ("2026-10-22", "ЗК-243", 1, 50, 4, {"D01": 4}, "Иванова", "Контроль строчки"),
        ("2026-10-23", "ЗК-244", 2, 40, 2, {"D04": 2}, "Сидорова", "Отклонение геометрии"),
        ("2026-10-23", "ЗК-244", 3, 50, 5, {"D03": 3, "D05": 3}, "Петров", "Проверить режим нанесения клея"),
        ("2026-10-24", "ЗК-245", 5, 50, 1, {"D07": 1}, "Иванова", "Повреждение коробки"),
        ("2026-10-24", "ЗК-245", 4, 50, 2, {"D06": 2}, "Сидорова", "Проверить состав отделочного материала"),
        ("2026-10-25", "ЗК-246", 1, 50, 3, {"D01": 3}, "Петров", "Контроль швейного участка"),
        ("2026-10-25", "ЗК-246", 3, 50, 2, {"D03": 1, "D05": 1}, "Иванова", "Настройка оборудования"),
    ]
    records = []
    for i, item in enumerate(raw, 1):
        dt, order, op_idx, inspected, defective, defects, inspector, note = item
        records.append({
            "id": f"QC-{i:04d}", "date": dt, "order": order,
            "product": PRODUCTS[(i - 1) % len(PRODUCTS)],
            "operation": OPERATIONS[op_idx], "inspected": inspected,
            "defective": defective, "defects": defects,
            "inspector": inspector, "note": note,
        })
    return records


class QualityModel:
    def __init__(self) -> None:
        self.records: list[dict[str, Any]] = make_seed_records()
        self.next_id = len(self.records) + 1

    def add_inspection(self, record: dict[str, Any]) -> None:
        if record["inspected"] <= 0:
            raise ValueError("Размер проверенной выборки должен быть больше нуля.")
        if record["defective"] < 0 or record["defective"] > record["inspected"]:
            raise ValueError("Количество дефектных изделий должно быть от 0 до размера выборки.")
        if not record["order"].strip():
            raise ValueError("Укажите номер производственного заказа или партии.")
        if not record["inspector"].strip():
            raise ValueError("Укажите контролёра.")
        if not record["date"].strip():
            raise ValueError("Укажите дату контроля.")
        datetime.strptime(record["date"], "%Y-%m-%d")
        known = set(DEFECT_CATALOG)
        if any(k not in known or int(v) < 0 for k, v in record["defects"].items()):
            raise ValueError("Проверьте список видов дефектов и их количество.")
        defect_events = sum(int(v) for v in record["defects"].values())
        if defect_events == 0 and record["defective"] > 0:
            raise ValueError("Для дефектных изделий добавьте хотя бы один вид дефекта.")
        if defect_events < record["defective"]:
            raise ValueError("Количество зарегистрированных событий дефектов не может быть меньше количества дефектных изделий.")
        if record["defective"] == 0 and defect_events > 0:
            raise ValueError("Нельзя зарегистрировать дефекты, если дефектных изделий указано 0.")
        new_record = dict(record)
        new_record["id"] = f"QC-{self.next_id:04d}"
        new_record["defects"] = {k: int(v) for k, v in record["defects"].items() if int(v) > 0}
        self.records.append(new_record)
        self.next_id += 1

    def delete_inspection(self, record_id: str) -> bool:
        before = len(self.records)
        self.records = [r for r in self.records if r["id"] != record_id]
        return len(self.records) < before

    def save(self, path: str) -> None:
        payload = {"version": APP_VERSION, "records": self.records, "next_id": self.next_id}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    def load(self, path: str) -> None:
        with open(path, "r", encoding="utf-8") as f:
            payload = json.load(f)
        records = payload.get("records")
        if not isinstance(records, list):
            raise ValueError("Файл проекта не содержит корректного списка контрольных записей.")
        for row in records:
            for key in ("id", "date", "order", "product", "operation", "inspected", "defective", "defects", "inspector"):
                if key not in row:
                    raise ValueError(f"В записи отсутствует поле {key}.")
        self.records = records
        self.next_id = int(payload.get("next_id", len(records) + 1))

    def export_csv(self, path: str) -> None:
        fields = ["id", "date", "order", "product", "operation", "inspected", "defective", "defect_rate_pct", "defect_events", "inspector", "note", "defects"]
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=fields, delimiter=";")
            writer.writeheader()
            for r in self.records:
                inspected = int(r["inspected"])
                defective = int(r["defective"])
                writer.writerow({
                    **{k: r.get(k, "") for k in fields if k not in ("defect_rate_pct", "defect_events", "defects")},
                    "defect_rate_pct": round(defective / inspected * 100, 2) if inspected else 0,
                    "defect_events": sum(int(v) for v in r.get("defects", {}).values()),
                    "defects": json.dumps(r.get("defects", {}), ensure_ascii=False),
                })


def calculate_kpis(records: list[dict[str, Any]]) -> dict[str, float]:
    inspected = sum(int(r["inspected"]) for r in records)
    defective = sum(int(r["defective"]) for r in records)
    events = sum(sum(int(v) for v in r.get("defects", {}).values()) for r in records)
    # TASK 1: рассчитать долю дефектных изделий и выход годной продукции.
    # ЗАДАНИЕ 1. Рассчитайте долю дефектных изделий и выход годной продукции (2 строки).
    # Замените заглушки формулами, используя defective и inspected.
    defect_rate = 100 * defective / inspected if inspected else 0.0
    yield_rate = 100 * (inspected - defective) / inspected if inspected else 0.0
    # ЗАДАНИЕ 2. Рассчитайте взвешенное число дефектов и индекс дефектности (2 строки).
    # Учитывайте вес серьёзности из DEFECT_CATALOG[code]["weight"].
    weighted_events = sum(q * DEFECT_CATALOG[c]["weight"] for r in records for c, q in r["defects"].items() if c in DEFECT_CATALOG)
    risk_score = 1000 * weighted_events / inspected if inspected else 0.0
    losses = calculate_losses(records)["total"]
    return {"inspected": inspected, "defective": defective, "events": events,
            "defect_rate": defect_rate, "yield_rate": yield_rate, "risk_score": risk_score, "losses": losses}


def aggregate_defects(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    counts = {code: 0 for code in DEFECT_CATALOG}
    for r in records:
        for code, qty in r.get("defects", {}).items():
            if code in counts:
                counts[code] += int(qty)
    rows = []
    total = sum(counts.values())
    for code, qty in sorted(counts.items(), key=lambda x: x[1], reverse=True):
        if qty == 0:
            continue
        info = DEFECT_CATALOG[code]
        rows.append({"code": code, "name": info["name"], "operation": info["operation"],
                     "severity": info["severity"], "count": qty,
                     "share": qty / total * 100 if total else 0.0})
    return rows


def calculate_pareto(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = aggregate_defects(records)
    total = sum(row["count"] for row in rows)
    cumulative = 0
    for row in rows:
        # TASK 3: дополнить расчёт накопленного количества и доли Парето.
        # ЗАДАНИЕ 3. Дополните расчёт накопленной доли Парето (2 строки).
        cumulative += row["count"]
        row["cumulative_pct"] = 100 * cumulative / total if total else 0.0
    return rows


def calculate_control_chart(records: list[dict[str, Any]]) -> dict[str, Any]:
    ordered = sorted(records, key=lambda r: (r["date"], r["id"]))
    total_n = sum(int(r["inspected"]) for r in ordered)
    total_d = sum(int(r["defective"]) for r in ordered)
    p_bar = total_d / total_n if total_n else 0.0
    n_bar = total_n / len(ordered) if ordered else 0.0
    # TASK 4: вычислить стандартное отклонение доли и контрольные границы p-карты.
    # ЗАДАНИЕ 4. Рассчитайте sigma, верхнюю и нижнюю контрольные границы (3 строки).
    sigma = math.sqrt(p_bar * (1-p_bar) / n_bar) if n_bar else 0.0
    ucl = min(1.0, p_bar + 3*sigma)
    lcl = max(0.0, p_bar - 3*sigma)
    points = []
    for r in ordered:
        n = int(r["inspected"])
        p = int(r["defective"]) / n if n else 0.0
        points.append({"label": r["id"], "date": r["date"], "p": p, "n": n,
                       "out_of_control": (p > ucl or p < lcl)})
    return {"points": points, "p_bar": p_bar, "ucl": ucl, "lcl": lcl, "n_bar": n_bar}


def calculate_losses(records: list[dict[str, Any]]) -> dict[str, Any]:
    by_defect = {code: 0 for code in DEFECT_CATALOG}
    for r in records:
        for code, qty in r.get("defects", {}).items():
            if code in by_defect:
                by_defect[code] += int(qty)
    details = []
    total = 0.0
    for code, qty in by_defect.items():
        unit_cost = float(DEFECT_CATALOG[code]["cost"])
        # ЗАДАНИЕ 5. Рассчитайте потери по категории и накопите общую сумму (2 строки).
        amount = qty * unit_cost  # замените заглушку формулой количества на стоимость
        total += amount  # замените заглушку накоплением рассчитанной суммы
        if qty:
            details.append({"code": code, "name": DEFECT_CATALOG[code]["name"],
                            "count": qty, "unit_cost": unit_cost, "amount": amount})
    # TASK 5: рассчитать суммарные потери и средние потери на один дефект.
    defect_events = sum(by_defect.values())
    average = total / defect_events if defect_events else 0.0
    return {"details": sorted(details, key=lambda x: x["amount"], reverse=True),
            "total": total, "events": defect_events, "average": average}


def quality_assessment(records: list[dict[str, Any]]) -> dict[str, Any]:
    kpi = calculate_kpis(records)
    critical = sum(
        int(qty)
        for r in records for code, qty in r.get("defects", {}).items()
        if code in DEFECT_CATALOG and DEFECT_CATALOG[code]["severity"] == "Критический"
    )
    # TASK 6: сформировать заключение на основе доли дефектных изделий и критических дефектов.
    # ЗАДАНИЕ 6. Сформируйте заключение по уровню качества (3 строки).
    # Критические дефекты или дефектность >= 8% требуют корректирующих действий;
    # при дефектности от 4% требуется наблюдение; иначе качество стабильно.
    status = ("Требуются корректирующие действия" if critical or kpi["defect_rate"] >= 8 else "Требуется наблюдение" if kpi["defect_rate"] >= 4 else "Качество стабильно")  # замените заглушку трёхстрочным условным выражением
    return {"status": status, "critical_events": critical, "kpi": kpi}


class QualityApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1280x820")
        self.minsize(1050, 700)
        self.model = QualityModel()
        self.pending_defects: dict[str, int] = {}
        self.current_path: str | None = None
        self._configure_style()
        self._build_header()
        self._build_tabs()
        self.refresh_all()

    def _configure_style(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TNotebook.Tab", padding=(14, 8), font=("Segoe UI", 10, "bold"))
        style.configure("Treeview", rowheight=27, font=("Segoe UI", 9))
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))
        style.configure("Title.TLabel", font=("Segoe UI", 17, "bold"), foreground="#17324D")
        style.configure("Sub.TLabel", font=("Segoe UI", 9), foreground="#52677A")
        style.configure("KPI.TLabel", font=("Segoe UI", 19, "bold"), foreground="#17324D")
        style.configure("KPIName.TLabel", font=("Segoe UI", 9), foreground="#52677A")
        style.configure("Accent.TButton", font=("Segoe UI", 9, "bold"), padding=7)

    def _build_header(self) -> None:
        header = ttk.Frame(self, padding=(16, 10))
        header.pack(fill="x")
        title_box = ttk.Frame(header)
        title_box.pack(side="left", fill="x", expand=True)
        ttk.Label(title_box, text="Система управления качеством продукции", style="Title.TLabel").pack(anchor="w")
        ttk.Label(title_box, text="Учебная модель отдела технического контроля обувного предприятия", style="Sub.TLabel").pack(anchor="w", pady=(2, 0))
        actions = ttk.Frame(header)
        actions.pack(side="right")
        ttk.Button(actions, text="Новый проект", command=self.new_project).pack(side="left", padx=3)
        ttk.Button(actions, text="Открыть", command=self.open_project).pack(side="left", padx=3)
        ttk.Button(actions, text="Сохранить", command=self.save_project).pack(side="left", padx=3)
        ttk.Button(actions, text="Экспорт CSV", command=self.export_csv).pack(side="left", padx=3)
        ttk.Separator(self, orient="horizontal").pack(fill="x")

    def _build_tabs(self) -> None:
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=12, pady=10)
        self.tab_overview = ttk.Frame(self.nb, padding=12)
        self.tab_entry = ttk.Frame(self.nb, padding=12)
        self.tab_journal = ttk.Frame(self.nb, padding=12)
        self.tab_pareto = ttk.Frame(self.nb, padding=12)
        self.tab_control = ttk.Frame(self.nb, padding=12)
        self.tab_losses = ttk.Frame(self.nb, padding=12)
        for frame, title in [
            (self.tab_overview, "Обзор"), (self.tab_entry, "Регистрация контроля"),
            (self.tab_journal, "Журнал контроля"), (self.tab_pareto, "Парето-дефектов"),
            (self.tab_control, "Контрольная карта"), (self.tab_losses, "Потери и отчёт")]:
            self.nb.add(frame, text=title)
        self._build_overview_tab()
        self._build_entry_tab()
        self._build_journal_tab()
        self._build_pareto_tab()
        self._build_control_tab()
        self._build_losses_tab()

    def _build_overview_tab(self) -> None:
        f = self.tab_overview
        ttk.Label(f, text="Текущее состояние качества", font=("Segoe UI", 14, "bold")).pack(anchor="w", pady=(0, 10))
        cards = ttk.Frame(f)
        cards.pack(fill="x")
        self.kpi_labels: dict[str, ttk.Label] = {}
        metrics = [("inspected", "Проверено изделий"), ("defective", "Дефектных изделий"),
                   ("defect_rate", "Доля дефектных"), ("yield_rate", "Выход годных"),
                   ("risk_score", "Индекс дефектности"), ("losses", "Оценка потерь")]
        for i, (key, name) in enumerate(metrics):
            card = tk.Frame(cards, bg="#F1F5F8", highlightbackground="#D6E0E8", highlightthickness=1, padx=12, pady=10)
            card.grid(row=0, column=i, sticky="nsew", padx=4)
            cards.columnconfigure(i, weight=1)
            tk.Label(card, text=name, bg="#F1F5F8", fg="#52677A", font=("Segoe UI", 9)).pack(anchor="w")
            value = tk.Label(card, text="—", bg="#F1F5F8", fg="#17324D", font=("Segoe UI", 17, "bold"))
            value.pack(anchor="w", pady=(5, 0))
            self.kpi_labels[key] = value
        status_box = ttk.LabelFrame(f, text="Оценка состояния", padding=12)
        status_box.pack(fill="x", pady=14)
        self.status_label = ttk.Label(status_box, text="—", font=("Segoe UI", 12, "bold"))
        self.status_label.pack(anchor="w")
        self.status_detail = ttk.Label(status_box, text="", wraplength=1000)
        self.status_detail.pack(anchor="w", pady=(4, 0))
        bottom = ttk.Frame(f)
        bottom.pack(fill="both", expand=True)
        top = ttk.LabelFrame(bottom, text="Дефекты по технологическим участкам", padding=8)
        top.pack(side="left", fill="both", expand=True, padx=(0, 6))
        self.operation_tree = self._make_tree(top, [("operation", "Участок", 240), ("events", "Дефектов", 90), ("share", "Доля, %", 90)])
        self.operation_tree.pack(fill="both", expand=True)
        recent = ttk.LabelFrame(bottom, text="Последние контрольные записи", padding=8)
        recent.pack(side="left", fill="both", expand=True, padx=(6, 0))
        self.recent_tree = self._make_tree(recent, [("date", "Дата", 90), ("order", "Заказ", 90), ("operation", "Операция", 180), ("rate", "Дефектность", 95)])
        self.recent_tree.pack(fill="both", expand=True)

    def _build_entry_tab(self) -> None:
        f = self.tab_entry
        ttk.Label(f, text="Регистрация результатов контроля", font=("Segoe UI", 14, "bold")).pack(anchor="w", pady=(0, 8))
        ttk.Label(f, text="Одна запись описывает одну проверку партии на конкретной технологической операции. Виды дефектов добавляются в список до сохранения.", wraplength=1100).pack(anchor="w", pady=(0, 10))
        body = ttk.Frame(f)
        body.pack(fill="both", expand=True)
        left = ttk.LabelFrame(body, text="Параметры контрольной проверки", padding=12)
        left.pack(side="left", fill="y", padx=(0, 10))
        right = ttk.LabelFrame(body, text="Обнаруженные дефекты в проверке", padding=12)
        right.pack(side="left", fill="both", expand=True)
        self.entry_vars: dict[str, tk.StringVar] = {}
        fields = [
            ("date", "Дата контроля", date.today().isoformat()),
            ("order", "Заказ / партия", "ЗК-250"),
            ("product", "Изделие", PRODUCTS[0]),
            ("operation", "Технологическая операция", OPERATIONS[0]),
            ("inspected", "Проверено изделий, шт.", "50"),
            ("defective", "Дефектных изделий, шт.", "0"),
            ("inspector", "Контролёр", "Иванова"),
            ("note", "Комментарий", ""),
        ]
        for key, label, default in fields:
            row = ttk.Frame(left)
            row.pack(fill="x", pady=4)
            ttk.Label(row, text=label, width=25).pack(side="left", anchor="w")
            var = tk.StringVar(value=default)
            self.entry_vars[key] = var
            if key == "product":
                widget = ttk.Combobox(row, textvariable=var, values=PRODUCTS, state="readonly", width=28)
            elif key == "operation":
                widget = ttk.Combobox(row, textvariable=var, values=OPERATIONS, state="readonly", width=28)
            else:
                widget = ttk.Entry(row, textvariable=var, width=31)
            widget.pack(side="left", fill="x", expand=True)
        ttk.Separator(left).pack(fill="x", pady=10)
        ttk.Label(left, text="Дата задаётся в формате ГГГГ-ММ-ДД", foreground="#607487").pack(anchor="w")
        defect_line = ttk.Frame(right)
        defect_line.pack(fill="x", pady=(0, 8))
        self.defect_choice = tk.StringVar(value=next(iter(DEFECT_CATALOG)))
        self.defect_qty = tk.StringVar(value="1")
        ttk.Label(defect_line, text="Вид дефекта").pack(side="left")
        self.defect_combo = ttk.Combobox(defect_line, textvariable=self.defect_choice,
            values=[f"{code} — {data['name']}" for code, data in DEFECT_CATALOG.items()], width=30, state="readonly")
        self.defect_combo.current(0)
        self.defect_combo.pack(side="left", padx=5)
        ttk.Label(defect_line, text="Количество").pack(side="left", padx=(10, 0))
        ttk.Entry(defect_line, textvariable=self.defect_qty, width=7).pack(side="left", padx=5)
        ttk.Button(defect_line, text="Добавить дефект", width=18, command=self.add_pending_defect).pack(side="left", padx=5)
        self.pending_tree = self._make_tree(right, [("code", "Код", 70), ("name", "Дефект", 250), ("operation", "Типовая операция", 190), ("severity", "Серьёзность", 120), ("qty", "Количество", 90)])
        self.pending_tree.pack(fill="both", expand=True)
        actions = ttk.Frame(right)
        actions.pack(fill="x", pady=(10, 0))
        ttk.Button(actions, text="Удалить выбранный дефект", command=self.remove_pending_defect).pack(side="left")
        ttk.Button(actions, text="Очистить список", command=self.clear_pending_defects).pack(side="left", padx=6)
        ttk.Button(actions, text="Сохранить контрольную запись", style="Accent.TButton", command=self.save_inspection).pack(side="right")

    def _build_journal_tab(self) -> None:
        f = self.tab_journal
        ttk.Label(f, text="Журнал контрольных проверок", font=("Segoe UI", 14, "bold")).pack(anchor="w", pady=(0, 8))
        self.journal_tree = self._make_tree(f, [
            ("id", "Номер", 85), ("date", "Дата", 95), ("order", "Заказ", 90),
            ("product", "Изделие", 210), ("operation", "Операция", 180),
            ("inspected", "Проверено", 85), ("defective", "Дефектных", 85),
            ("rate", "Дефектность, %", 105), ("inspector", "Контролёр", 110)])
        self.journal_tree.pack(fill="both", expand=True)
        self.journal_tree.bind("<<TreeviewSelect>>", self.show_record_details)
        bottom = ttk.Frame(f)
        bottom.pack(fill="x", pady=(8, 0))
        self.record_detail = ttk.Label(bottom, text="Выберите запись, чтобы увидеть состав дефектов.", wraplength=850)
        self.record_detail.pack(side="left", fill="x", expand=True)
        ttk.Button(bottom, text="Удалить выбранную запись", command=self.delete_selected_record).pack(side="right")

    def _build_pareto_tab(self) -> None:
        f = self.tab_pareto
        ttk.Label(f, text="Анализ Парето по видам дефектов", font=("Segoe UI", 14, "bold")).pack(anchor="w")
        ttk.Label(f, text="Столбцы показывают число зарегистрированных дефектов; линия — накопленную долю. Анализ помогает определить несколько категорий, формирующих основную часть проблем.", wraplength=1100).pack(anchor="w", pady=(4, 8))
        self.pareto_canvas = tk.Canvas(f, background="white", height=390, highlightthickness=1, highlightbackground="#D8E1E8")
        self.pareto_canvas.pack(fill="both", expand=True)
        self.pareto_canvas.bind("<Configure>", lambda _e: self.draw_pareto(calculate_pareto(self.model.records)))
        table_frame = ttk.LabelFrame(f, text="Расчётная таблица", padding=6)
        table_frame.pack(fill="x", pady=(8, 0))
        self.pareto_tree = self._make_tree(table_frame, [("code", "Код", 65), ("name", "Вид дефекта", 240), ("count", "Количество", 90), ("share", "Доля, %", 90), ("cum", "Накопленная доля, %", 150)])
        self.pareto_tree.pack(fill="x")

    def _build_control_tab(self) -> None:
        f = self.tab_control
        ttk.Label(f, text="Контрольная карта доли дефектных изделий (p-карта)", font=("Segoe UI", 14, "bold")).pack(anchor="w")
        ttk.Label(f, text="Каждая точка соответствует одной контрольной проверке. Центральная линия — средняя доля дефектных изделий, верхняя и нижняя границы — расчётные контрольные пределы.", wraplength=1100).pack(anchor="w", pady=(4, 8))
        self.control_canvas = tk.Canvas(f, background="white", height=410, highlightthickness=1, highlightbackground="#D8E1E8")
        self.control_canvas.pack(fill="both", expand=True)
        self.control_canvas.bind("<Configure>", lambda _e: self.refresh_control_chart())
        self.control_summary = ttk.Label(f, text="", font=("Segoe UI", 10, "bold"))
        self.control_summary.pack(anchor="w", pady=8)
        ttk.Label(f, text="Учебная интерпретация: выход точки за границу является сигналом для проверки причины. Он не доказывает автоматически наличие конкретной неисправности.", foreground="#52677A", wraplength=1100).pack(anchor="w")

    def _build_losses_tab(self) -> None:
        f = self.tab_losses
        ttk.Label(f, text="Экономическая оценка дефектов", font=("Segoe UI", 14, "bold")).pack(anchor="w", pady=(0, 8))
        ttk.Label(f, text="Расчёт использует условную стоимость устранения одного зарегистрированного дефекта. Это учебная оценка, а не бухгалтерская себестоимость брака.", wraplength=1100).pack(anchor="w", pady=(0, 8))
        cards = ttk.Frame(f)
        cards.pack(fill="x", pady=(0, 10))
        self.loss_total = ttk.Label(cards, text="Оценка потерь: —", font=("Segoe UI", 13, "bold"))
        self.loss_total.pack(side="left", padx=(0, 24))
        self.loss_avg = ttk.Label(cards, text="Средняя оценка на дефект: —", font=("Segoe UI", 11))
        self.loss_avg.pack(side="left")
        frame = ttk.LabelFrame(f, text="Потери по категориям дефектов", padding=6)
        frame.pack(fill="both", expand=True)
        self.loss_tree = self._make_tree(frame, [("code", "Код", 70), ("name", "Вид дефекта", 270), ("count", "Количество", 100), ("unit", "Условная стоимость, руб.", 170), ("amount", "Оценка потерь, руб.", 180)])
        self.loss_tree.pack(fill="both", expand=True)
        note = ttk.LabelFrame(f, text="Справочник условных стоимостей", padding=8)
        note.pack(fill="x", pady=(10, 0))
        ttk.Label(note, text="Стоимость задаётся в DEFECT_CATALOG в поле cost. При интерпретации результата учитывайте, что повторный дефект одного изделия может учитываться как отдельное событие.", wraplength=1100).pack(anchor="w")

    def _make_tree(self, parent: tk.Widget, columns: list[tuple[str, str, int]]) -> ttk.Treeview:
        ids = [c[0] for c in columns]
        tree = ttk.Treeview(parent, columns=ids, show="headings", height=9)
        for key, title, width in columns:
            tree.heading(key, text=title)
            tree.column(key, width=width, minwidth=55, anchor="center" if key not in ("name", "product", "operation") else "w")
        return tree

    def add_pending_defect(self) -> None:
        choice = self.defect_choice.get().split(" — ")[0].strip()
        try:
            qty = int(self.defect_qty.get())
            if qty <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Некорректное количество", "Введите положительное целое количество дефектов.")
            return
        if choice not in DEFECT_CATALOG:
            messagebox.showerror("Неизвестный дефект", "Выберите вид дефекта из справочника.")
            return
        self.pending_defects[choice] = self.pending_defects.get(choice, 0) + qty
        self.refresh_pending_tree()

    def refresh_pending_tree(self) -> None:
        self.pending_tree.delete(*self.pending_tree.get_children())
        for code, qty in self.pending_defects.items():
            info = DEFECT_CATALOG[code]
            self.pending_tree.insert("", "end", iid=code, values=(code, info["name"], info["operation"], info["severity"], qty))

    def remove_pending_defect(self) -> None:
        sel = self.pending_tree.selection()
        if sel:
            self.pending_defects.pop(sel[0], None)
            self.refresh_pending_tree()

    def clear_pending_defects(self) -> None:
        self.pending_defects.clear()
        self.refresh_pending_tree()

    def save_inspection(self) -> None:
        try:
            record = {
                "date": self.entry_vars["date"].get().strip(),
                "order": self.entry_vars["order"].get().strip(),
                "product": self.entry_vars["product"].get(),
                "operation": self.entry_vars["operation"].get(),
                "inspected": int(self.entry_vars["inspected"].get()),
                "defective": int(self.entry_vars["defective"].get()),
                "defects": dict(self.pending_defects),
                "inspector": self.entry_vars["inspector"].get().strip(),
                "note": self.entry_vars["note"].get().strip(),
            }
            self.model.add_inspection(record)
        except ValueError as exc:
            messagebox.showerror("Не удалось сохранить запись", str(exc) or "Проверьте введённые данные.")
            return
        messagebox.showinfo("Контроль зарегистрирован", "Результаты проверки добавлены в журнал и аналитические расчёты обновлены.")
        self.entry_vars["order"].set("")
        self.entry_vars["inspected"].set("50")
        self.entry_vars["defective"].set("0")
        self.entry_vars["note"].set("")
        self.clear_pending_defects()
        self.refresh_all()
        self.nb.select(self.tab_journal)

    def show_record_details(self, _event: Any = None) -> None:
        sel = self.journal_tree.selection()
        if not sel:
            return
        rid = sel[0]
        row = next((r for r in self.model.records if r["id"] == rid), None)
        if not row:
            return
        descriptions = [f"{code}: {DEFECT_CATALOG[code]['name']} — {qty} ед." for code, qty in row.get("defects", {}).items()]
        text = "; ".join(descriptions) if descriptions else "Дефекты не зарегистрированы"
        self.record_detail.configure(text=f"{rid}. {row.get('note', '')} Состав дефектов: {text}")

    def delete_selected_record(self) -> None:
        sel = self.journal_tree.selection()
        if not sel:
            messagebox.showwarning("Не выбрана запись", "Выберите контрольную запись в журнале.")
            return
        rid = sel[0]
        if messagebox.askyesno("Подтверждение", f"Удалить контрольную запись {rid}? Аналитика будет пересчитана."):
            self.model.delete_inspection(rid)
            self.refresh_all()

    def refresh_all(self) -> None:
        self.refresh_overview()
        self.refresh_journal()
        self.refresh_pareto()
        self.refresh_control_chart()
        self.refresh_losses()

    def refresh_overview(self) -> None:
        kpi = calculate_kpis(self.model.records)
        values = {
            "inspected": f"{kpi['inspected']:,}".replace(",", " "),
            "defective": f"{kpi['defective']:,}".replace(",", " "),
            "defect_rate": f"{kpi['defect_rate']:.2f}%",
            "yield_rate": f"{kpi['yield_rate']:.2f}%",
            "risk_score": f"{kpi['risk_score']:.1f}",
            "losses": f"{kpi['losses']:,.0f} ₽".replace(",", " "),
        }
        for key, value in values.items():
            self.kpi_labels[key].configure(text=value)
        assess = quality_assessment(self.model.records)
        self.status_label.configure(text=assess["status"])
        self.status_detail.configure(text=(
            f"Критических дефектов зарегистрировано: {assess['critical_events']}. "
            f"Всего проверено: {kpi['inspected']} изделий; дефектных: {kpi['defective']}; "
            f"зарегистрировано событий дефектов: {kpi['events']}."
        ))
        self.operation_tree.delete(*self.operation_tree.get_children())
        by_op = {op: 0 for op in OPERATIONS}
        total_events = 0
        for r in self.model.records:
            n = sum(int(v) for v in r.get("defects", {}).values())
            by_op[r["operation"]] = by_op.get(r["operation"], 0) + n
            total_events += n
        for op, qty in sorted(by_op.items(), key=lambda x: x[1], reverse=True):
            self.operation_tree.insert("", "end", values=(op, qty, f"{qty / total_events * 100:.1f}" if total_events else "0.0"))
        self.recent_tree.delete(*self.recent_tree.get_children())
        for r in sorted(self.model.records, key=lambda x: (x["date"], x["id"]), reverse=True)[:8]:
            rate = int(r["defective"]) / int(r["inspected"]) * 100 if int(r["inspected"]) else 0
            self.recent_tree.insert("", "end", values=(r["date"], r["order"], r["operation"], f"{rate:.1f}%"))

    def refresh_journal(self) -> None:
        self.journal_tree.delete(*self.journal_tree.get_children())
        for r in sorted(self.model.records, key=lambda x: (x["date"], x["id"]), reverse=True):
            rate = int(r["defective"]) / int(r["inspected"]) * 100 if int(r["inspected"]) else 0
            self.journal_tree.insert("", "end", iid=r["id"], values=(r["id"], r["date"], r["order"], r["product"], r["operation"], r["inspected"], r["defective"], f"{rate:.2f}", r["inspector"]))
        self.record_detail.configure(text="Выберите запись, чтобы увидеть состав дефектов.")

    def refresh_pareto(self) -> None:
        rows = calculate_pareto(self.model.records)
        self.pareto_tree.delete(*self.pareto_tree.get_children())
        for row in rows:
            self.pareto_tree.insert("", "end", values=(row["code"], row["name"], row["count"], f"{row['share']:.1f}", f"{row['cumulative_pct']:.1f}"))
        self.draw_pareto(rows)

    def draw_pareto(self, rows: list[dict[str, Any]]) -> None:
        c = self.pareto_canvas
        c.delete("all")
        w = max(c.winfo_width(), 700)
        h = max(c.winfo_height(), 330)
        left, right, top, bottom = 65, 55, 30, 75
        plot_w, plot_h = w - left - right, h - top - bottom
        c.create_text(left, 12, anchor="w", text="Количество дефектов", fill="#334B60", font=("Segoe UI", 9, "bold"))
        if not rows:
            c.create_text(w / 2, h / 2, text="Нет зарегистрированных дефектов", fill="#6A7D8D")
            return
        max_count = max(row["count"] for row in rows) or 1
        n = len(rows)
        slot = plot_w / n
        bar_w = min(48, slot * 0.58)
        points = []
        for i, row in enumerate(rows):
            x = left + slot * (i + 0.5)
            bh = row["count"] / max_count * plot_h
            y = top + plot_h - bh
            c.create_rectangle(x - bar_w / 2, y, x + bar_w / 2, top + plot_h, fill="#4E87B7", outline="")
            c.create_text(x, y - 12, text=str(row["count"]), fill="#29445B", font=("Segoe UI", 8, "bold"))
            label = row["code"]
            c.create_text(x, top + plot_h + 18, text=label, fill="#52677A", font=("Segoe UI", 8))
            py = top + plot_h - row["cumulative_pct"] / 100 * plot_h
            points.append((x, py))
        for j in range(5):
            y = top + plot_h - j * plot_h / 4
            c.create_line(left, y, left + plot_w, y, fill="#E6ECF1")
            c.create_text(left - 10, y, text=str(int(max_count * j / 4)), anchor="e", fill="#788A98", font=("Segoe UI", 8))
            c.create_text(left + plot_w + 8, y, text=f"{j * 25}%", anchor="w", fill="#788A98", font=("Segoe UI", 8))
        if len(points) >= 2:
            coords = [v for point in points for v in point]
            c.create_line(*coords, fill="#D56A4A", width=2, smooth=False)
        for x, y in points:
            c.create_oval(x - 4, y - 4, x + 4, y + 4, fill="#D56A4A", outline="white")
        c.create_line(left, top + plot_h, left + plot_w, top + plot_h, fill="#718391")
        c.create_text(left + plot_w / 2, h - 20, text="Категории дефектов (по убыванию частоты)", fill="#52677A", font=("Segoe UI", 9))
        c.create_text(w - 10, top + 8, text="Накопленная доля", anchor="e", fill="#D56A4A", font=("Segoe UI", 8, "bold"))

    def refresh_control_chart(self) -> None:
        data = calculate_control_chart(self.model.records)
        c = self.control_canvas
        c.delete("all")
        w = max(c.winfo_width(), 700)
        h = max(c.winfo_height(), 340)
        left, right, top, bottom = 65, 25, 25, 55
        pw, ph = w - left - right, h - top - bottom
        points = data["points"]
        if not points:
            c.create_text(w / 2, h / 2, text="Нет данных для контрольной карты")
            self.control_summary.configure(text="")
            return
        values = [p["p"] for p in points] + [data["ucl"], data["p_bar"], data["lcl"]]
        ymax = max(0.1, min(1.0, max(values) * 1.25))
        ymax = max(ymax, data["ucl"] * 1.2, 0.1)
        def ycoord(val: float) -> float:
            return top + ph - (val / ymax) * ph
        for j in range(6):
            val = ymax * j / 5
            y = ycoord(val)
            c.create_line(left, y, left + pw, y, fill="#E6ECF1")
            c.create_text(left - 8, y, text=f"{val * 100:.1f}%", anchor="e", fill="#718391", font=("Segoe UI", 8))
        for val, color, dash, label in [(data["ucl"], "#C05A4D", (5, 3), "ВКГ"), (data["p_bar"], "#3C7DAB", (), "CL"), (data["lcl"], "#C05A4D", (5, 3), "НКГ")]:
            y = ycoord(val)
            c.create_line(left, y, left + pw, y, fill=color, width=2, dash=dash)
            c.create_text(left + pw - 5, y - 8, text=f"{label} {val * 100:.2f}%", anchor="e", fill=color, font=("Segoe UI", 8, "bold"))
        n = len(points)
        slot = pw / max(n, 1)
        coords = []
        out_count = 0
        for i, p in enumerate(points):
            x = left + slot * (i + 0.5)
            y = ycoord(p["p"])
            coords.extend([x, y])
            color = "#C34F44" if p["out_of_control"] else "#397FA9"
            out_count += int(p["out_of_control"])
            c.create_oval(x - 5, y - 5, x + 5, y + 5, fill=color, outline="white", width=1)
            c.create_text(x, top + ph + 17, text=p["label"].replace("QC-", ""), fill="#63798A", font=("Segoe UI", 7))
        if len(points) > 1:
            c.create_line(*coords, fill="#397FA9", width=2)
        c.create_text(left, 10, anchor="w", text="Доля дефектных изделий по контрольным проверкам", fill="#334B60", font=("Segoe UI", 9, "bold"))
        self.control_summary.configure(text=f"Средняя доля p̄ = {data['p_bar'] * 100:.2f}% | ВКГ = {data['ucl'] * 100:.2f}% | НКГ = {data['lcl'] * 100:.2f}% | Точек за границами: {out_count}")

    def refresh_losses(self) -> None:
        data = calculate_losses(self.model.records)
        self.loss_total.configure(text=f"Оценка потерь: {data['total']:,.0f} ₽".replace(",", " "))
        self.loss_avg.configure(text=f"Средняя оценка на дефект: {data['average']:,.0f} ₽".replace(",", " "))
        self.loss_tree.delete(*self.loss_tree.get_children())
        for row in data["details"]:
            self.loss_tree.insert("", "end", values=(row["code"], row["name"], row["count"], f"{row['unit_cost']:.0f}", f"{row['amount']:.0f}"))

    def new_project(self) -> None:
        if not messagebox.askyesno("Новый проект", "Создать новый проект и заменить текущие контрольные записи демонстрационным набором?"):
            return
        self.model = QualityModel()
        self.current_path = None
        self.refresh_all()

    def save_project(self) -> None:
        path = self.current_path or filedialog.asksaveasfilename(title="Сохранить проект контроля качества", defaultextension=".json", filetypes=[("Проект QMS", "*.json")])
        if not path:
            return
        try:
            self.model.save(path)
            self.current_path = path
            messagebox.showinfo("Проект сохранён", f"Данные сохранены в файл:\n{path}")
        except (OSError, TypeError, ValueError) as exc:
            messagebox.showerror("Ошибка сохранения", str(exc))

    def open_project(self) -> None:
        path = filedialog.askopenfilename(title="Открыть проект контроля качества", filetypes=[("Проект QMS", "*.json"), ("Все файлы", "*.*")])
        if not path:
            return
        try:
            self.model.load(path)
            self.current_path = path
            self.refresh_all()
            messagebox.showinfo("Проект открыт", "Контрольные записи загружены.")
        except (OSError, json.JSONDecodeError, ValueError, KeyError, TypeError) as exc:
            messagebox.showerror("Ошибка открытия", str(exc))

    def export_csv(self) -> None:
        path = filedialog.asksaveasfilename(title="Экспорт журнала контроля", defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if not path:
            return
        try:
            self.model.export_csv(path)
            messagebox.showinfo("Экспорт завершён", f"Журнал сохранён в CSV:\n{path}")
        except OSError as exc:
            messagebox.showerror("Ошибка экспорта", str(exc))


def run_self_test() -> None:
    """Проверка исходных данных и запуска расчётных модулей до выполнения заданий."""
    records = make_seed_records()
    assert records and all(int(r["inspected"]) > 0 for r in records)
    assert isinstance(calculate_kpis(records), dict)
    assert isinstance(calculate_pareto(records), list)
    assert isinstance(calculate_control_chart(records), dict)
    assert isinstance(calculate_losses(records), dict)
    assert isinstance(quality_assessment(records), dict)
    print("OK: исходные данные и интерфейсные расчётные модули доступны. Выполните шесть заданий для корректной аналитики.")


if __name__ == "__main__":
    import sys
    if "--test" in sys.argv:
        run_self_test()
    else:
        app = QualityApp()
        app.mainloop()
