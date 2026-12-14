"""Практика 1. Диалог агентов с независимой историей сообщений.

Запуск: LMS_URL=http://localhost:1234/v1 LMS_MODEL=имя_модели python3 "Диалог агентов.py"
"""
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen

API = os.environ.get("LMS_URL", "http://localhost:1234/v1").rstrip("/")
MODEL = os.environ.get("LMS_MODEL", "Qwen3-VL-4B-Instruct")


class Agent:
    def __init__(self, role, instruction):
        self.role = role
        self.messages = [{"role": "system", "content": instruction}]

    def say(self, message):
        messages = self.messages + [{"role": "user", "content": message}]
        request = Request(API + "/chat/completions",
                          json.dumps({"model": MODEL, "messages": messages,
                                      "max_tokens": 220, "temperature": 0.6}).encode(),
                          {"Content-Type": "application/json"})
        with urlopen(request, timeout=180) as response:
            reply = json.load(response)["choices"][0]["message"]["content"].strip()
        if not reply:
            raise ValueError("Модель вернула пустую реплику")
        self.messages = messages + [{"role": "assistant", "content": reply}]
        return reply


SCENARIOS = [
    ("Учёный-оптимист", "Опиши конкретную задачу учёного, которую можно автоматизировать.",
     "Учёный-скептик", "Проверяй аргументы собеседника и предложи практическую проверку.",
     "Сможет ли ИИ полностью заменить учёного?"),
    ("Научный руководитель", "Помоги студенту сформулировать проверяемую гипотезу и выбрать метрику.",
     "Студент", "Предложи простой эксперимент для курсовой и учитывай замечания руководителя.",
     "Как проверить, что новое правило диспетчеризации сокращает опоздания заказов?"),
    ("Начальник цеха", "Предложи план для выполнения срочного заказа на 100 пар обуви.",
     "Логист", "Оцени потребность в материалах, риск задержек и альтернативы.",
     "Сто пар обуви нужны к пятнице, а следующая поставка кожи ожидается в четверг. Как построить план?"),
]


def run():
    output = Path(__file__).with_name(os.environ.get("DIALOG_REPORT", "Практика 1 — диалоги.md"))
    text = ["# Диалог двух языковых агентов", "",
            f"Модель: {MODEL}. Каждый агент хранит собственную историю. Последняя реплика одного агента становится входом другого. Для каждого сценария история начинается заново."]
    for first, rule1, second, rule2, topic in SCENARIOS:
        agents = [Agent(role, f"Ты — {role}. {rule} Отвечай на русском, 2–3 предложения. Реагируй на слова собеседника.")
                  for role, rule in [(first, rule1), (second, rule2)]]
        text.extend(["", f"## {first} и {second}", "", f"Тема — {topic}", "", f"Инструкции ролей — «{rule1}» и «{rule2}»."])
        incoming = topic
        for turn in range(6):
            agent = agents[turn % 2]
            incoming = agent.say(incoming)
            text.extend(["", f"**{agent.role}.** {incoming}"])
        output.write_text("\n".join(text) + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    run()
