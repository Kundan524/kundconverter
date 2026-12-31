# KUND Converter — शुरुआती Conversion Engine

यह सिर्फ पहला prototype है, पूरी public website नहीं।

## अभी क्या काम करता है
- `.bhumap` extension स्वीकार करता है।
- GZIP + JSON BHUMAP संरचना की बुनियादी जाँच करता है।
- सफल जाँच के बाद मूल bytes को बिना बदले `.kund` नाम से देता है।
- Download से पहले byte-for-byte verification करता है।

## अभी क्या काम नहीं करता
- PDF conversion जानबूझकर बंद है (`501` response)। PDF के लिए सही BHUMAP-compatible geometry/text engine और quality tests बनाने होंगे।
- Login, 5-दिन storage, automatic expiry, database, public hosting और website design अभी शामिल नहीं हैं।
- यह prototype production deployment के लिए तैयार नहीं है।

## अपने कंप्यूटर पर चलाना
Python 3.10+ चाहिए।

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
uvicorn app:app --reload
```

फिर browser में `http://127.0.0.1:8000/docs` खोलें।
`POST /convert` में `.bhumap` फाइल upload करके जाँचें।

## Upload limit
शुरुआती परीक्षण के लिए 100 MB की सीमा है। यह स्थायी product quota नहीं है।
Hosting और memory/storage capacity तय होने पर इसे सुरक्षित रूप से बदला जाएगा।

## सुरक्षा नोट
अभी uploaded files स्थायी रूप से store नहीं होतीं; output temporary file है और response के बाद हटाई जाती है।
Production में private object storage, 120-hour expiry, backup/log retention policy, malware checks,
rate limiting और authentication/session protections जोड़ना आवश्यक होगा।
