from google import genai
import os

# Thay KEY của bạn vào đây
API_KEY = "AIzaSyDMw6jPp0dH2bagKq3S55-0HDfabhvNZAc"
client = genai.Client(api_key=API_KEY)

print("Đang quét các model bạn có quyền truy cập...")
# Dùng thuộc tính 'supported_actions' như lỗi đã chỉ ra
for model in client.models.list():
    if "generateContent" in model.supported_actions:
        print(f"✅ Model có thể dùng: {model.name}")