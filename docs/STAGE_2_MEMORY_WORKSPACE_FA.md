# مرحله دوم NICK: حافظه، تاریخچه و فضای کاری کنترل‌شده

قابلیت‌های افزوده‌شده:
- پایگاه SQLite محلی برای تاریخچه وظایف و خروجی نقش‌ها.
- حافظه پایدار کلید/مقدار پروژه.
- دفتر تصمیم‌ها با وضعیت CONFIRMED، OPEN، PROPOSAL و REJECTED.
- ثبت منشأ منابع GitHub همراه مسیر، URL و SHA-256 متن واردشده.
- تزریق حافظه و تصمیم‌ها به زمینه اجرای عامل‌ها.
- اعمال پیشنهاد فایل فقط با تأیید صریح کاربر.
- محدودسازی مسیر فایل به ریشه workspace؛ مسیر مطلق و parent traversal رد می‌شود.
- نوشتن اتمیک فایل.

فرمان‌های جدید:
- nick history
- nick memory
- nick remember KEY VALUE
- nick decision KEY STATUS DETAIL
- nick apply-proposal proposal.json --workspace . --approve

کنترل‌ها:
- بدون پرچم approve هیچ فایلی نوشته نمی‌شود.
- NICK خودکار روی GitHub push نمی‌کند.
- کدهای مخازن خارجی اجرا نمی‌شوند.
- حافظه محلی در .nick/nick.sqlite3 قرار می‌گیرد و نباید حاوی اسرار API باشد.
- نتیجه نهایی آزمون باید از GitHub Actions بررسی شود.
