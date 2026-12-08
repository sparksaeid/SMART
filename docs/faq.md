# Frequently Asked Questions / پرسش‌های پرتکرار

## English

### What is Smart?

Smart is a Telegram bot and Mini App for testing and running versioned forex strategies on
MetaTrader 5 accounts. It does not hold funds; your broker does.

### Can Smart trade without my approval?

No. New accounts are monitor-only. Paper trading runs on simulated funds. Live trading requires the
minimum paper period, a completed checklist and a running Risk Guard. You can pause or stop an
instance at any time, and the emergency stop flattens a live instance after a hold-to-confirm.

### What is paper trading?

Paper trading uses real market data and the same engine, risk, session and news logic as live, but
orders are simulated. No order reaches a broker. Use it to validate a strategy before live access.

### Why does a backtest differ from paper or live?

Backtests use stored candles and a deterministic fill/cost model. Paper and live use the live feed,
real spread/slippage and broker execution. Results are expected to differ; compare the same period
and cost settings.

### What do drawdown, profit factor and R mean?

- **Drawdown**: the fall from an equity peak, in percent or money.
- **Profit factor**: gross profit divided by gross loss; above 1 is profitable before costs.
- **R**: profit or loss divided by the initial risk (entry to stop). +2R means twice the risk.
- **Win rate**: winning trades divided by closed trades.

### Which brokers and symbols are supported?

Aron MT5 accounts with investor login for monitoring. The default symbol list is EURUSD, GBPUSD,
USDJPY, AUDUSD, USDCAD, USDCHF, NZDUSD and XAUUSD. Symbols are validated against the broker's specs.

### What data does Smart store and how do I delete it?

Smart stores your Telegram identity, consent, settings, masked account details, encrypted broker
credentials, strategy instances, backtests, trades, notifications and audit records. Settings has
JSON/CSV export and account deletion. Deletion stops terminals, purges credentials and user data,
keeps the minimum audit record and soft-deletes the user.

### Is Smart available in Persian?

Yes. The Mini App and bot are fa/en with RTL/LTR layouts, Persian numbers and localized dates.
Financial identifiers such as EURUSD stay LTR.

### What happens during high-impact news?

NewsGate blocks new entries around configured high-impact events; existing positions keep their
broker stop-loss and take-profit. Admins can review the calendar and sync or import events.

### Is Smart regulated or financial advice?

No. Smart is software. Trading leveraged products carries a risk of loss and is not suitable for
everyone. You are responsible for your broker relationship, jurisdiction and risk.

## فارسی

### Smart چیست؟

Smart یک ربات تلگرام و مینی‌اپ برای آزمون و اجرای استراتژی‌های نسخه‌بندی‌شدهٔ فارکس روی حساب‌های
MetaTrader 5 است. پول شما نزد کارگزار می‌ماند و Smart دارایی نگه نمی‌دارد.

### آیا Smart بدون تأیید من معامله می‌کند؟

نه. حساب تازه فقط پایش می‌شود. معاملهٔ کاغذی با سرمایهٔ شبیه‌سازی‌شده اجرا می‌شود. معاملهٔ زنده
به گذراندن دورهٔ کاغذی، تکمیل چک‌لیست و فعال بودن Risk Guard نیاز دارد. هر زمان می‌توانید اجرا را
متوقف کنید؛ توقف اضطراری پس از نگه‌داشتن دکمه، پوزیشن‌های زنده را می‌بندد.

### معاملهٔ کاغذی چیست؟

معاملهٔ کاغذی از دادهٔ واقعی بازار و همان موتور، ریسک، جلسات و فیلتر خبریِ حالت زنده استفاده
می‌کند، اما سفارش‌ها شبیه‌سازی می‌شوند و به کارگزار نمی‌رسند.

### چرا نتیجهٔ بک‌تست با کاغذی یا زنده فرق دارد؟

بک‌تست از کندل‌های ذخیره‌شده و مدل قطعیِ اجرا و هزینه استفاده می‌کند. کاغذی و زنده از فید زنده،
اسپرد و لغزش واقعی و اجرای کارگزار استفاده می‌کنند. برای مقایسه، بازه و تنظیمات هزینه را یکسان
کنید.

### افت سرمایه، فاکتور سود و R چه معنایی دارند؟

- **افت سرمایه**: فاصلهٔ منحنی سرمایه از سقف قبلی، به درصد یا پول.
- **فاکتور سود**: سود ناخالص تقسیم بر زیان ناخالص؛ بالای ۱ یعنی سودده پیش از هزینه‌ها.
- **R**: سود یا زیان تقسیم بر ریسک اولیه (ورود تا حد ضرر). +2R یعنی دو برابر ریسک.
- **نرخ برد**: معاملات برنده تقسیم بر معاملات بسته‌شده.

### چه کارگزار و نمادهایی پشتیبانی می‌شوند؟

حساب‌های Aron MT5 با دسترسی سرمایه‌گذار برای پایش. فهرست پیش‌فرض نمادها: EURUSD، GBPUSD،
USDJPY، AUDUSD، USDCAD، USDCHF، NZDUSD و XAUUSD. نمادها با مشخصات کارگزار بررسی می‌شوند.

### Smart چه داده‌ای ذخیره می‌کند و چگونه حذف کنم؟

هویت تلگرام، تأییدها، تنظیمات، مشخصات پوشانده‌شدهٔ حساب، رمزهای رمزنگاری‌شدهٔ کارگزار، اجراها،
بک‌تست‌ها، معاملات، اعلان‌ها و ممیزی. در تنظیمات، خروجی JSON/CSV و حذف حساب وجود دارد. حذف،
ترمینال‌ها را متوقف و داده‌های شما را پاک می‌کند؛ حداقل رکورد ممیزی می‌ماند و کاربر به‌صورت
نرم حذف می‌شود.

### آیا Smart فارسی است؟

بله. مینی‌اپ و ربات دو زبانهٔ fa/en با چیدمان راست‌به‌چپ و چپ‌به‌راست، اعداد فارسی و تاریخ محلی
هستند. شناسه‌های مالی مثل EURUSD چپ‌به‌راست می‌مانند.

### هنگام خبرهای مهم چه اتفاقی می‌افتد؟

NewsGate ورودهای تازه را حول رویدادهای مهمِ تنظیم‌شده می‌بندد؛ پوزیشن‌های باز حد ضرر و حد سود
کارگزار را نگه می‌دارند. مدیر می‌تواند تقویم را بررسی و رویدادها را همگام یا وارد کند.

### آیا Smart تحت نظارت است یا مشاورهٔ مالی می‌دهد؟

نه. Smart نرم‌افزار است. معاملهٔ اهرمی ریسک زیان دارد و برای همه مناسب نیست. مسئولیت رابطه با
کارگزار، حوزهٔ قضایی و ریسک با شماست.
