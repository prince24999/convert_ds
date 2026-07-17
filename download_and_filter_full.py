import re
import json
import os
import pandas as pd
from datasets import load_dataset
from tqdm import tqdm

# Cấu hình tên file
RAW_BACKUP_FILE = "medical_customer_care_raw.jsonl"
FILTERED_JSON_FILE = "hoanmy_filtered_full.json"
FILTERED_EXCEL_FILE = "hoanmy_filtered_full.xlsx"

# Biến dùng để tách text (đã sửa lỗi không tìm thấy pattern)
INST_PATTERN = r"\[INST\](.*?)\[/INST\](.*?)</s>"

# ==========================================
# 1. Tải dữ liệu hoặc Đọc từ File Local
# ==========================================
dataset = []
if os.path.exists(RAW_BACKUP_FILE):
    print(f"Bước 1: Đã tìm thấy file raw local '{RAW_BACKUP_FILE}'. Đang đọc dữ liệu...")
    with open(RAW_BACKUP_FILE, "r", encoding="utf-8") as f:
        for line in f:
            dataset.append(json.loads(line))
    print(f"-> Đã đọc xong {len(dataset)} dòng từ file backup.")
else:
    print("Bước 1: Không thấy file raw. Đang tải từ Hugging Face...")
    raw_ds = load_dataset("DR-DRR/Medical_Customer_care", split="train")
    # Lưu backup ngay lập tức
    with open(RAW_BACKUP_FILE, "w", encoding="utf-8") as f:
        for row in tqdm(raw_ds, desc="Ghi file backup"):
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    dataset = list(raw_ds)
    print(f"[OK] Đã tải và sao lưu {len(dataset)} dòng.")

# ==========================================
# 2. Cấu hình lọc
# ==========================================
CONFIG = {
    "1_Huong_Dan_Kham": {
        "keywords": [r"\bwhere is\b", r"\bhow to register\b", r"\bhow can i register\b", 
        r"\bprocess\b", r"\bprocedure\b", r"\bguideline\b", r"\bpreparation\b", 
        r"\bcheckup\b", r"\bphysical exam\b", r"\bappointment\b", r"\bbooking\b", 
        r"\bmap\b", r"\bdirection\b", r"\bhow to get to\b", r"\blocation\b"],
        "limit": None 
    },
    "2_Sang_Loc_Trieu_Chung": {
        "keywords": [r"\bcough\b", r"\bfever\b", r"\bpain\b", r"\bsymptom\b",r"\bdizzy\b",
        r"\bvomit\b",r"\bbleeding\b", r"\bthroat\b", r"\bchest\b", r"\bstomach\b"],
        "limit": 20000 
    },
    "3_Xoa_Diu_Khach_Hang": {
        "keywords": [r"\bworried\b", r"\bscared\b", r"\bafraid\b", r"\bpainful\b", r"\bemergency\b",
        r"\bcomplain\b", r"\bwaiting too long\b", r"\bangry\b", r"\bdisappointed\b",
        r"\bpanic\b", r"\banxious\b", r"\bfrustrated\b", r"\bterrified\b", r"\bdelay\b"],
        "limit": 20000 
    },
    "4_Dang_Ky_Thu_Phi_Hoa_Don": {
        "keywords": [r"\bfee\b", r"\bcost\b", r"\bpayment\b", r"\bbill\b", r"\binvoice\b", 
        r"\binsurance\b", r"\bprice\b", r"\bhow much\b", r"\bcard\b", r"\breceipt\b",
        r"\bco-pay\b", r"\bdeductible\b", r"\brefund\b", r"\bdeposit\b", r"\bcharge\b"],
        "limit": None 
    }
}

EXCLUDE_KEYWORDS = [r"explain the importance", r"provide guidance on", r"describe the", 
                    r"what is the difference", r"how does", r"explain how", r"write an essay",
                    r"summarize", r"explain in detail", r"provide an overview"]

def extract_matched_categories(user_question):
    user_question_lower = user_question.lower()
    for pattern in EXCLUDE_KEYWORDS:
        if re.search(pattern, user_question_lower):
            return []
    matched_cats = []
    for category, config in CONFIG.items():
        for pattern in config["keywords"]:
            if re.search(pattern, user_question_lower):
                matched_cats.append(category)
                break
    return matched_cats

# ==========================================
# 3. Tiến hành quét dữ liệu
# ==========================================
filtered_data_store = {cat: [] for cat in CONFIG.keys()}

print("\nBước 2: Tiến hành quét dữ liệu...")
for row in tqdm(dataset, desc="Đang lọc"):
    row_text = row.get('text', '')
    match = re.search(INST_PATTERN, row_text, re.DOTALL)
    
    if match:
        user_question = match.group(1).strip()
        assistant_response = match.group(2).strip()
        
        matched_categories = extract_matched_categories(user_question)
        
        for cat in matched_categories:
            limit = CONFIG[cat]["limit"]
            if limit is None or len(filtered_data_store[cat]) < limit:
                filtered_data_store[cat].append({
                    "question": user_question,
                    "answer": assistant_response
                })

# ==========================================
# 4. Lưu kết quả
# ==========================================
print("\nBước 3: Đang lưu kết quả...")

# Lưu JSON
with open(FILTERED_JSON_FILE, "w", encoding="utf-8") as f:
    json.dump(filtered_data_store, f, ensure_ascii=False, indent=2)

# Lưu Excel và thông báo kết quả
try:
    with pd.ExcelWriter(FILTERED_EXCEL_FILE, engine='openpyxl') as writer:
        for cat, items in filtered_data_store.items():
            if items:
                df = pd.DataFrame(items)
                df.to_excel(writer, sheet_name=cat, index=False)
    
    # --- ĐOẠN CODE "ĐIỂM DANH" MỚI THÊM VÀO ---
    print(f"\n✅ HOÀN THÀNH!")
    print(f"File đã sẵn sàng tại: {os.path.abspath(FILTERED_EXCEL_FILE)}")
    print("Điểm danh số lượng mẫu đã lọc:")
    for cat, items in filtered_data_store.items():
        print(f"  -> Sheet '{cat}': Đã ghi {len(items)} dòng.")
    # ------------------------------------------
    
except Exception as e:
    print(f"Lỗi xuất Excel: {e}")