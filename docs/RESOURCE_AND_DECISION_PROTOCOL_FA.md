# پروتکل ثبت منابع و تصمیم‌ها

## ساختار پوشه‌ها
- `research/sources/`: ثبت منابع خام و فراداده
- `research/observations/`: مشاهدات استخراج‌شده، بدون تبدیل خودکار به قانون
- `research/requirements/`: ماتریس نیازمندی‌ها
- `decisions/`: تصمیم‌های تأییدشده و درخواست‌های تصمیم
- `tasks/`: بسته‌های کاری عامل‌ها
- `reports/`: گزارش‌های آزمون و تحویل

## شناسه‌گذاری
- منابع: SRC-0001
- مشاهده: OBS-0001
- نیازمندی: REQ-0001
- تصمیم: DEC-0001
- کار: TASK-0001
شناسه‌ها یکتا و پایدارند؛ شناسه حذف‌شده دوباره استفاده نشود.

## رکورد منبع
هر منبع باید شامل source_id، kind، title، origin، captured_at، locator و notes باشد. برای ویدئو duration و timestamp، برای تصویر image_index و region، برای سند page/section ثبت شود. فایل اصلی بدون اجازه تغییر یا حذف نشود.

## رکورد مشاهده
هر OBS شامل source_id، locator دقیق، raw_observation، interpretation جداگانه، confidence و extractor است. اگر عنصر در تصویر/ویدئو قابل تشخیص نیست، مقدار نامعلوم ثبت شود؛ حدس ممنوع.

## رکورد نیازمندی
هر REQ شامل requirement_id، statement، status، source_ids، observation_ids، rationale، acceptance_criteria و implementation_notes است. status فقط CONFIRMED، OPEN، PROPOSAL یا OBSERVATION است.

## تغییر وضعیت
- OBSERVATION به‌طور خودکار CONFIRMED نمی‌شود.
- PROPOSAL فقط با شناسه تصمیم کاربر به CONFIRMED تبدیل می‌شود.
- OPEN فقط پس از پاسخ/تصمیم کاربر یا شاهد کافی و تأییدشده بسته می‌شود.
- در صورت تعارض، هر دو شاهد حفظ و REQ به OPEN برگردانده می‌شود تا تصمیم روشن شود.
- هر تغییر وضعیت باید در decision log با تاریخ، عامل، دلیل و مرجع ثبت شود.

## ممانعت از پیاده‌سازی
کد تولیدی نباید به REQ با وضعیت OPEN، PROPOSAL یا OBSERVATION متکی باشد. اگر یک قابلیت بخشی CONFIRMED و بخشی OPEN دارد، فقط بخش مستقل و تأییدشده قابل پیاده‌سازی است.
