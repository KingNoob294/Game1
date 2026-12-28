# معماری فنی نسخه ۱

## تصمیم‌های معماری
- موتور: Godot 4.x، زبان GDScript.
- هدف اولیه: Android.
- طراحی 2D-first.
- لایه شبیه‌سازی مستقل از SceneTree و authoritative؛ UI فقط نمایش و ارسال Command.
- AI آفلاین و deterministic؛ ورودی AI فقط observation مجاز از state.
- هسته بازی بدون وابستگی اجباری به شبکه یا LLM.

## لایه‌ها
1. Domain: مدل‌های خالص Country، Region، World و مقادیر دامنه.
2. Simulation: ساعت، Tick، Command Gateway، Event Queue و هماهنگ‌کننده.
3. Systems: Population، Economy، Construction، Territory، Ground، Naval، Air، Missile، SAM، Trade، Diplomacy و AI.
4. Presentation: صحنه‌ها، رابط کاربری، نقشه و بازخورد بصری.
5. Infrastructure: ذخیره/بارگذاری، تنظیمات، لاگ و ابزار توسعه.

## قراردادها
- UI مجاز به تغییر مستقیم state نیست؛ فقط Command معتبر ارسال می‌کند.
- سیستم‌ها تغییرات را از مسیرهای کنترل‌شده اعمال و Event منتشر می‌کنند.
- Command نامعتبر باید بدون تغییر state رد شود.
- زمان‌سنج‌ها و تصمیم‌های زمان‌محور باید از SimulationClock تبعیت کنند؛ pause همه آن‌ها را متوقف می‌کند.
- ذخیره بازی باید نسخه schema داشته باشد.
- RNG باید seed قابل ثبت داشته باشد تا بازپخش و آزمون deterministic ممکن باشد.

## ترتیب پیشنهادی توسعه
1. Domain و Simulation Core
2. اقتصاد و جمعیت
3. زمین و تصرف زمینی
4. ساخت‌وساز
5. تجارت و حمل‌ونقل
6. دیپلماسی
7. AI
8. نیروی دریایی و هوایی
9. موشک و پدافند
10. UI، ذخیره و بهینه‌سازی Android

## آزمون
- Unit tests برای قواعد هر سیستم
- Integration tests برای تعامل سیستم‌ها
- Simulation tests برای رفتار AI در سناریوهای کنترل‌شده
- Performance tests برای Tick، حافظه و مقیاس نقشه
- Policy audit برای ممنوعیت تصرف هوایی و تبدیل کارگر به سرباز

## موارد باز
نرخ Tick، مقیاس زمان، مدل دقیق Command/Event، schema ذخیره، جزئیات تعادل و فرمول‌های عددی باز هستند و باید پیش از تثبیت پیاده‌سازی تصمیم‌گیری شوند.
