import requests
from config import BOT_TOKEN

print("1. Отправь боту одну или несколько картинок (фото или файлы).")
print("2. Нажми Enter, когда всё отправишь...\n")
input()

url = f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates"
data = requests.get(url).json()

found = 0
for update in reversed(data['result']):
    msg = update.get('message')
    if msg and msg.get('photo'):
        file_id = msg['photo'][-1]['file_id']
        print(f"📸 Фото #{found + 1}:")
        print(f"{file_id}\n")
        found += 1
    elif msg and msg.get('document'):
        file_id = msg['document']['file_id']
        print(f"📄 Файл #{found + 1}:")
        print(f"{file_id}\n")
        found += 1

if found == 0:
    print("❌ Не вижу ни одного фото или файла. Попробуй ещё раз.")
else:
    print(f"✅ Найдено: {found}")
