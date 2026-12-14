"""Дистанционный вариант учебного цикла на публичных демонстрациях Krea и Qwen."""
import base64, json, re, urllib.request
from html import escape
from pathlib import Path
from io import BytesIO
from PIL import Image

output=Path(__file__).parent/'Генерация'
output.mkdir(exist_ok=True)
KREA='https://krea-krea-2.hf.space'
QWEN='https://prithivmlmods-qwen3-vl-outpost.hf.space'
def call(server,method,data):
    endpoint=f'{server}/gradio_api/call/{method}'
    request=urllib.request.Request(endpoint,json.dumps({'data':data}).encode(),{'Content-Type':'application/json'})
    with urllib.request.urlopen(request,timeout=60) as response:
        event=json.load(response)['event_id']
    kind=None
    with urllib.request.urlopen(endpoint+'/'+event,timeout=240) as stream:
        for line in stream:
            text=line.decode().strip()
            if text.startswith('event:'):kind=text[6:].strip()
            elif text.startswith('data:') and kind=='error':raise RuntimeError('Сервис вернул ошибку: '+text[:300])
            elif text.startswith('data:') and kind=='complete':return json.loads(text[5:])
    raise RuntimeError('Сервис не вернул результат')
def vision(text,img):
    buf=BytesIO();img.convert('RGB').save(buf,format='JPEG',quality=84)
    uri='data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode()
    answer=call(QWEN,'run_router',['Qwen3-VL-4B-Instruct',text,uri,220,0.3,.9,50,1.1,60])[0]
    if not answer or '[ERROR]' in answer:raise RuntimeError(str(answer)[:350])
    return answer.strip()
def image_for(prompt,seed,dest):
    record=call(KREA,'generate',[prompt,'','Turbo',8,0,512,512,seed,False])
    urllib.request.urlretrieve(record[0]['url'],dest)
    with Image.open(dest) as im:im.verify()
def run(concept,limit,threshold):
    path=output/(concept+'.json')
    history=json.loads(path.read_text()) if path.exists() else []
    for i in range(len(history),limit):
        if history and history[-1]['fit']>=threshold:break
        if not history:
            prompt=vision('Ignore the blank canvas. Write one concrete English text-to-image prompt of under 55 words showing the concept '+concept+'. Return only the English prompt.', Image.new('RGB',(128,128),'white'))
        else:
            prev=history[-1]
            prompt=vision('Improve this English prompt to convey '+concept+'. Previous prompt: '+prev['prompt']+'. Previous evaluation: '+prev['feedback']+'. Give only a revised prompt, under 55 words.',Image.open(output/prev['file']))
        seed=42+i
        dest=output/f'{concept}-{i+1}.png'
        (output/f'{concept}-{i+1}-prompt.txt').write_text(prompt)
        image_for(prompt,seed,dest)
        feedback=vision('Evaluate how well this generated picture conveys the concept '+concept+'. Return exactly two lines: fit=0.XX on the first, and one specific recommendation on the second. Use a score between zero and one.',Image.open(dest))
        match=re.search(r'fit\s*[=:]\s*(0(?:[.,]\d+)?|1(?:[.,]0+)?)',feedback,re.I)
        if not match:raise ValueError('Оценка не распознана: '+feedback)
        history.append(dict(iteration=i+1,prompt=prompt,seed=seed,feedback=feedback,fit=float(match[1].replace(',','.')),file=dest.name))
        path.write_text(json.dumps(history,ensure_ascii=False,indent=2))
    return history
if __name__=='__main__':
    report=['<!doctype html><meta charset="utf-8"><title>Генерация · эксперимент</title><style>body{max-width:820px;margin:40px auto;font:16px/1.5 system-ui}img{max-width:400px;width:100%}</style><h1>Агентный цикл генерации</h1><p>Krea-2 Turbo, 512×512, 8 шагов; Qwen3-VL-4B-Instruct формирует промпты и оценивает результат. Для первого текстового запроса в мультимодальный интерфейс передаётся белый холст. Генерация и оценка выполняются в публичных демонстрациях Hugging Face.</p>']
    for concept,limit,threshold in [('ритм сборочной линии',4,.92),('сложность',3,.90),('гармония',3,.90)]:
        history=run(concept,limit,threshold)
        report.append(f'<h2>{concept}</h2><p>Порог {threshold}, лимит {limit}. Лучшая оценка {max(x["fit"] for x in history):.2f}.</p>')
        for x in history:
            report.append(f'<h3>Итерация {x["iteration"]} · {x["fit"]:.2f}</h3><img src="{escape(x["file"])}"><p>{escape(x["prompt"])}</p><p>{escape(x["feedback"])}</p>')
        (output/'Эксперимент.html').write_text(''.join(report))
