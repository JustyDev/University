"""Воспроизведение сценариев методичек на предметных моделях исходных программ."""
from pathlib import Path
import copy,csv,json
from html import escape
import warehouse_inventory_lab as wh
import production_management as pm
import production_scheduling as ps
import quality_management_student as qm
import production_layout_designer as layout

out=Path(__file__).parent
sections=[]
def title(s): sections.append('<h2>'+escape(s)+'</h2>')
def note(s): sections.append('<p>'+escape(str(s))+'</p>')
def show(rows):
    if not rows:return
    keys=list(rows[0])
    def render(v):
        if isinstance(v,float): return f'{v:.3f}'.rstrip('0').rstrip('.')
        return str(v)
    sections.append('<table><tr>'+''.join('<th>'+escape(str(k))+'</th>' for k in keys)+'</tr>'+''.join('<tr>'+''.join('<td>'+escape(render(row[k]))+'</td>' for k in keys)+'</tr>' for row in rows)+'</table>')
def save_csv(name,rows):
    with (out/name).open('w',newline='',encoding='utf-8-sig') as file:
        w=csv.DictWriter(file,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def save_json(name,v): (out/name).write_text(json.dumps(v,ensure_ascii=False,indent=2))
title('3. Складской учёт')
w=wh.WarehouseModel()
note('Новая позиция — 10 люверсов по 14 руб. Стоимость склада выросла на 140 руб.; запас ниже минимума 12. Для подошв и стелек изменены пороги заказа и целевые уровни.')
doc,delta=w.count_adjust('MAT-001','A-01',30)
assert delta==0
note(f'Инвентаризация {doc} подтвердила 30 пар, отклонение 0. Документ фиксирует факт проверки.')
for qty in [25,24,20]:
    try: result=w.receive('MAT-001',qty,'A-02')
    except ValueError as e:result=str(e)
    note(f'Попытка прихода {qty} в A-02: {result}. Свободно {w.location_free("A-02")}.')
w=wh.WarehouseModel()
order=w.create_order('Мастерская','FG-001',10)
def stock(s):
    return {'физический':w.total_stock(s),'резерв':w.reserved_total(s),'доступный':w.available_total(s),'заказать':next((r['suggested'] for r in w.replenishment_report() if r['sku']==s),0)}
rows=[stock('FG-001')]
w.reserve(order,'D-01',10);rows.append(stock('FG-001'))
w.cancel_order(order);rows.append(stock('FG-001'));show(rows)
note('Строки: до резерва, после резерва и после отмены. Резерв блокирует доступ, физический остаток меняется при отгрузке.')
w.receive('MAT-001',2,'A-01');w.move('MAT-001',2,'A-01','A-02');w.count_adjust('MAT-001','A-01',29)
for sku,qty in [('COMP-001',70),('FG-001',50)]:
    order=w.create_order('Учебный заказ',sku,qty)
    for strategy in ['nearest','stock']:
        plan,short=w.recommended_allocation(order,strategy)
        note(f'{sku}, {strategy}: {plan}, дефицит {short}, сумма расстояний адресов {sum(wh.LOCATIONS[l]["distance_m"] for l,q in plan)} м.')
    before=w.total_stock(sku);w.apply_recommended_allocation(order);assert w.total_stock(sku)==before
    w.ship_reserved(order);note(f'После отгрузки: {w.orders[order]["status"]}, физический остаток {w.total_stock(sku)}, стоимость запасов {w.inventory_value():.0f} руб.')
for operation in [lambda:w.receive('MAT-001',1,'D-01'),lambda:w.move('MAT-001',1,'A-01','D-01')]:
    snapshot=w.stock.copy()
    try:operation()
    except ValueError:assert w.stock==snapshot
    else:raise AssertionError('Ошибка проверки зоны')
show([{'партия':q,**{s:w.suggest_location(q,'MAT-001',s) for s in ['first','best','largest']}} for q in (5,20,40)])
note('Best fit сохраняет ячейку с наибольшим свободным местом для крупного прихода. При недостатке ёмкости рекомендация отсутствует.')
for limits in [(.8,.95),(.7,.9)]:
    note(f'ABC при границах {limits}: '+', '.join(r['sku']+' '+r['class'] for r in w.abc_analysis(*limits)))
note('ABC показывает вклад позиции в стоимость физического запаса. Сигнал пополнения зависит от доступного запаса после резерва. Итоговый бюджет '+str(sum(r['suggested']*wh.ITEMS[r['sku']]['unit_cost'] for r in w.replenishment_report()))+' руб., абсолютное расхождение инвентаризации 1 ед.')
order_check=w.create_order('Мастерская','MAT-001',5)
w.reserve(order_check,'A-01',5)
try:w.move('MAT-001',w.stock[('MAT-001','A-01')],'A-01','A-02')
except ValueError as e:note('Контроль перемещения резерва: '+str(e))
else:raise AssertionError('Резерв должен блокировать перемещение')
save_csv('3 — журнал склада.csv',w.ledger)
title('4. Управление производством')
m=pm.ProductionModel()
a=m.create_order('Заказчик А','FG-001',10,'Обычный','22.12.2026')
b=m.create_order('Заказчик Б','FG-002',500,'Срочный','23.12.2026')
note(f'Заказы {a} и {b}. Срочный заказ отображается первым. Для десяти ботинок требуется по десять единиц каждой позиции спецификации.')
materials=list(m.required_materials('FG-001',10))
def material_rows(state):
    return [{'этап':state,'код':k,'остаток':m.material_stock[k],'резерв':m.material_reserved_total(k),'доступно':m.material_available(k)} for k in materials[:2]]
rows=material_rows('До');m.reserve_materials(a);show(rows+material_rows('После'))
m.start_order(a)
try:m.register_operation(a,0,11,0,1)
except ValueError:pass
else:raise AssertionError('Превышение входного объёма должно блокироваться')
try:m.reserve_materials(b)
except ValueError as e:note(str(e))
for k,required in m.required_materials('FG-002',500).items():
    shortage=max(0,required-m.material_available(k))
    if shortage:
        before=m.material_stock[k];m.receive_material(k,shortage);note(f'{k}: приход {shortage}, остаток {before} → {m.material_stock[k]}.')
m.reserve_materials(b)
for i,step in enumerate(m.orders[a]['steps']):
    ready=m.step_available(m.orders[a],i)
    m.register_operation(a,i,9,1 if i==0 else 0,ready*step['minutes_per_unit']*(.85 if i==0 else 1.15))
show(m.operation_performance());show(m.workcenter_load())
assert m.finished_good(m.orders[a])==9 and m.orders[a]['status']=='Завершён'
note('После первой операции на следующую передано 9 годных из 10. Упаковка завершила заказ с одним браком. Эффективность выше 100% при выполнении быстрее норматива. Нагрузку наиболее занятого участка можно уменьшить переносом части срочного заказа на следующую смену.')
save_json('4 — производство.json',m.to_dict());restored=pm.ProductionModel();restored.load_dict(json.loads((out/'4 — производство.json').read_text()));assert restored.to_dict()==m.to_dict()
save_csv('4 — журнал производства.csv',m.ledger);note('Заказы и остатки совпали после загрузки JSON. В журнале CSV отражены время, событие, документ, объект и количество.')
title('5. Диспетчеризация производства')
m=ps.PlanningModel()
note('Цель — выбрать порядок диспетчеризации четырёх обувных заказов при ограниченной мощности. Все правила сравниваются при одинаковом портфеле.')
show(m.orders);show([{'код':code,'участок':data['name'],'машин':data['machines'],'эффективность':data['efficiency']} for code,data in m.work_centers.items()])
note('FIFO учитывает очередь поступления, SPT — кратчайшую операцию, EDD — ближайший срок. CR сопоставляет время до срока с оставшейся трудоёмкостью. Правило приоритета отдаёт ресурс более срочному заказчику.')
baseline=m.compare_rules();show(baseline)
best=min(baseline,key=lambda r:(r['weighted_tardiness'],r['tardiness'],r['makespan']))
note(f'При приоритете минимального взвешенного опоздания выбираем {best["rule"]}. Кратчайшая операция может задержать длинный срочный заказ, а ранний срок не учитывает оставшуюся длительность маршрута.')
rows=[]
for count in [3,1]:
    m.work_centers['SEW']['machines']=count
    for rule in ['EDD','CR']:
        m.build_schedule(rule);k=m.metrics();rows.append({'машины':count,'правило':rule,**{x:k[x] for x in ['makespan','on_time_pct','total_tardiness','weighted_tardiness']}})
show(rows)
note(f'Для EDD сокращение пошивочных машин с трёх до одной изменило горизонт с {rows[0]["makespan"]:.1f} до {rows[2]["makespan"]:.1f} мин, долю заказов в срок с {rows[0]["on_time_pct"]:.1f}% до {rows[2]["on_time_pct"]:.1f}%. Перестановка очереди не увеличивает физическую мощность участка.')
m=ps.PlanningModel()
for priority in [2,1]:
    next(o for o in m.orders if o['id']=='З-1004')['priority']=priority
    m.build_schedule('PRIORITY');note(f'Приоритет З-1004 = {priority}');show(m.order_metrics());note('Взвешенное опоздание: '+str(m.metrics()['weighted_tardiness']))
save_csv('5 — маршрутные операции.csv',[vars(o) for o in m.schedule])
sections.append('<figure><img style="max-width:100%" src="gantt.png"><figcaption>Диаграмма Ганта для правила EDD при трёх единицах швейного оборудования.</figcaption></figure>')
sections.append('<figure><img style="max-width:100%" src="analytics.png"><figcaption>Загрузка рабочих центров после сокращения числа швейных машин до одной.</figcaption></figure>')
title('6. Менеджмент качества')
q=qm.QualityModel();rows=[{'состояние':'База',**qm.calculate_kpis(q.records)}]
q.add_inspection({'date':'2026-10-26','order':'ЗК-250','product':qm.PRODUCTS[0],'operation':qm.OPERATIONS[1],'inspected':50,'defective':5,'defects':{'D01':3,'D04':2},'inspector':'Контролёр смены','note':'Проверка строчки и размеров'})
rows.append({'состояние':'После ЗК-250',**qm.calculate_kpis(q.records)});show(rows);pareto=qm.calculate_pareto(q.records);show(pareto);assert abs(pareto[-1]['cumulative_pct']-100)<1e-8
chart=qm.calculate_control_chart(q.records);note(f'p-карта: центр {chart["p_bar"]:.4f}, нижняя граница {chart["lcl"]:.4f}, верхняя {chart["ucl"]:.4f}. Вне границ: '+str([x['label'] for x in chart['points'] if x['out_of_control']]))
show(qm.calculate_losses(q.records)['details']);note(qm.quality_assessment(q.records)['status']+'. Несколько дефектов могут относиться к одной паре. Парето показывает частоту, стоимость устранения определяет финансовый приоритет. Проверить настройку швейной машины и шаблон размерного контроля.')
q.save(str(out/'6 — качество.json'));q.export_csv(str(out/'6 — контроль.csv'))
title('7. Проектирование цеха')
base=layout.make_demo_project()
def item(project,id):return next(x for x in project['equipment'] if x['id']==id)
def case(name,project):
    r=layout.analyze(project)
    return {'сценарий':name,'площадь оборудования, %':r['area_ratio'],'поток':r['total_flow'],'груз·м':r['transport_work'],'затраты':r['transport_cost'],'пиковая загрузка, %':r['max_util'],'предупреждения':str(r['warnings'])}
rows=[case('Исходная',base)]
near=copy.deepcopy(base);item(near,'EQ09').update(x=8,y=16);rows.append(case('Склад ближе к упаковке',near))
for cap in [35,50]:
    alt=copy.deepcopy(base);item(alt,'EQ03')['capacity']=cap;rows.append(case(f'Пошив: {cap}',alt))
alt=copy.deepcopy(base);alt['flows'][-1]['loads']=8;rows.append(case('Промежуточный контроль ×8',alt))
alt=copy.deepcopy(base);col=copy.deepcopy(item(alt,'EQ11'));col.update(id='Новая колонна',x=11,y=12);alt['equipment'].append(col);rows.append(case('Колонна 11,12',alt));col.update(x=15,y=8);rows.append(case('Колонна 15,8',alt));alt['room']['width']=34;rows.append(case('Ширина 34 м',alt));show(rows)
show(layout.analyze(base)['flow_rows'])
show(layout.analyze(base)['workcenters'])
r0=layout.analyze(base);r1=layout.analyze(near)
note(f'Обувь проходит раскрой, пошив, затяжку, крепление низа, отделку, контроль и упаковку. В базовом цехе {len(base["equipment"])} объектов и {len(base["flows"])} потоков, площадь помещения {r0["room_area"]:.0f} м².')
note(f'Перенос EQ09 изменяет транспортную работу на {r1["transport_work"]-r0["transport_work"]:+.2f} груз·м за смену и затраты на {r1["transport_cost"]-r0["transport_cost"]:+.2f}. Рекомендация: '+('принять новую планировку для следующей стадии проверки.' if r1["transport_work"]<r0["transport_work"] and not r1["warnings"] else 'оставить базовую планировку до устранения ограничений.'))
save_json('7 — исходный цех.json',base);save_json('7 — склад у упаковки.json',near)
note('Перенос склада меняет длину двух смежных потоков, от упаковки и к экспедиции. Сравнение суммарной работы учитывает частоту обоих потоков. Дополнительный контроль увеличивает число рейсов; снижение мощности изменяет загрузку без изменения геометрии. Перед физическим переносом проверить реальные проходы, коммуникации и доступ к оборудованию.')
sections.append('<figure><img style="max-width:100%" src="layout.png"><figcaption>Исходная планировка цеха с маршрутами материальных потоков.</figcaption></figure>')
html='<!doctype html><meta charset="utf-8"><title>Практика · логистика</title><style>body{max-width:1180px;margin:36px auto;font:15px/1.5 system-ui;color:#243737}table{border-collapse:collapse;display:block;overflow:auto}td,th{padding:5px 8px;border:1px solid #ced8d6}h2{margin-top:42px}</style><h1>Промышленная логистика · практические занятия 3–7</h1>'
(out/'Результаты практики.html').write_text(html+''.join(sections))
