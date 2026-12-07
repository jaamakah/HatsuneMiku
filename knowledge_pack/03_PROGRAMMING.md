# Programming Foundations | أساسيات البرمجة

## 1. حل المشكلة قبل كتابة الكود
- افهم المدخلات والمخرجات والقيود.
- قسّم المهمة إلى وظائف صغيرة.
- اكتب حالات اختبار قبل التعديل عند الإمكان.
- اختر أبسط تصميم يحقق المتطلبات.
- تعامل مع الأخطاء المتوقعة بوضوح.
- لا تخفِ الاستثناءات العامة دون تسجيلها أو إعادة عرضها.

## 2. Python
Python لغة عالية المستوى تستخدم في الأتمتة وتحليل البيانات وتطوير الويب والذكاء الاصطناعي.

المفاهيم الأساسية:
- Variables: أسماء تشير إلى قيم.
- Types: `str`, `int`, `float`, `bool`, `list`, `dict`, `tuple`, `set`.
- Conditions: `if / elif / else`.
- Loops: `for` و`while`.
- Functions: `def` مع معاملات وقيم إرجاع.
- Exceptions: `try / except / finally`.
- Modules: تنظيم الكود وإعادة استخدامه.
- Virtual environments: عزل مكتبات المشروع.

مثال:
```python
def average(values: list[float]) -> float:
    if not values:
        raise ValueError("values cannot be empty")
    return sum(values) / len(values)
```

## 3. إدارة بيئة Python
- أنشئ بيئة افتراضية لكل مشروع.
- ثبّت الحزم داخل البيئة.
- سجّل المتطلبات في `requirements.txt`.
- لا تخلط حزم Python النظامية مع حزم المشروع.
- احتفظ بنسخة من ملفات الإعداد قبل ترقية الحزم الأساسية.

أوامر شائعة:
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
```

## 4. JavaScript
JavaScript لغة أساسية للويب ويمكن استخدامها على الخادم عبر Node.js.
- `const` للمتغير الذي لا يعاد إسناده.
- `let` للمتغير القابل لإعادة الإسناد.
- Functions وObjects وArrays.
- Promises و`async/await` للعمليات غير المتزامنة.
- `try/catch` لمعالجة الأخطاء.
- لا تستخدم `eval` مع مدخلات غير موثوقة.

مثال:
```javascript
async function loadUser(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return await response.json();
}
```

## 5. APIs وHTTP
- GET: قراءة مورد.
- POST: إرسال بيانات أو إنشاء مورد.
- PUT/PATCH: تحديث مورد.
- DELETE: حذف مورد.
- Status 2xx: نجاح عام.
- 4xx: مشكلة في الطلب أو الصلاحيات.
- 5xx: مشكلة في الخادم.
استخدم HTTPS للاتصال الخارجي، ولا تضع API keys داخل الكود أو Git.

## 6. Git
Git نظام Version Control لتتبع تغييرات الملفات.
- `git status`: معرفة الملفات المعدلة.
- `git diff`: مراجعة التغييرات.
- `git add`: تجهيز تغييرات للـ commit.
- `git commit`: حفظ نقطة تغيير.
- `git log`: مراجعة التاريخ.
- استخدم Branches للتطوير المنفصل.
- لا ترفع `.env` أو كلمات المرور أو ملفات قواعد بيانات شخصية.

## 7. الاختبارات وجودة الكود
- Unit test: اختبار وظيفة صغيرة.
- Integration test: اختبار تعاون مكونات.
- Regression test: منع عودة خطأ قديم.
- Smoke test: تحقق سريع من بدء النظام.
- Static checks: صياغة وتنسيق وتحليل ساكن.
نجاح الاختبارات لا يثبت وحده أن الواجهة والصوت والأجهزة تعمل فعليًا.

## 8. Useful English terms
Algorithm, Data Structure, Function, Parameter, Return Value, Exception, Dependency, Virtual Environment, API, Endpoint, HTTP Status, Unit Test, Integration Test, Regression.

## 9. مصادر رسمية
- Python tutorial: https://docs.python.org/3/tutorial/
- Python on Windows: https://docs.python.org/3/using/windows.html
- JavaScript Guide (MDN): https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide
- Git Book: https://git-scm.com/book/en/v2
- Node.js documentation: https://nodejs.org/docs/latest/api/
