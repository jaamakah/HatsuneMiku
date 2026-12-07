# Voice Systems | أنظمة المحادثة الصوتية

## 1. خط المعالجة الصوتي
المحادثة الصوتية تتكون من مسارين مستقلين:

**Speech-to-Text (STT):**
Microphone → Audio capture → Resampling/format conversion → Voice activity handling → STT model → Transcript → Chat model.

**Text-to-Speech (TTS):**
Chat response → Text cleanup → Language detection → Voice selection → TTS engine → Audio output device.

فشل أي مرحلة قد يجعل الصوت يبدو وكأنه لا يعمل.

## 2. STT
- Vosk: تعرف محلي على الكلام عند توفير نموذج اللغة المناسب.
- faster-whisper: تحويل كلام إلى نص باستخدام نماذج Whisper.
- يجب التحقق من لغة النموذج، جهاز الإدخال، معدل العينة، وعدد القنوات.
- Whisper tiny/base/small خيارات مختلفة في السرعة والجودة والذاكرة.
- لا يعني تثبيت مكتبة STT أن نموذج التعرف قد تم تنزيله.

## 3. TTS
- Windows SAPI: يعتمد على الأصوات المثبتة في Windows.
- pyttsx3: واجهة Python لمحركات TTS المحلية.
- Piper: محرك عصبي محلي يحتاج ملفات صوت النموذج وملف JSON الموافق.
- اسم الصوت أو كلمة Female في اسم الملف ليست إثباتًا كافيًا لجودة النطق أو دعم اللغة.
- يجب اختبار كل صوت بنص عربي وإنجليزي على الجهاز المستهدف.

## 4. تشخيص الميكروفون
1. اختر الميكروفون الصحيح في Windows.
2. افحص إذن Microphone privacy.
3. تحقق من مستوى الإدخال أثناء الكلام.
4. اختبر التسجيل خارج Tsuki.
5. اختبر التسجيل داخل Tsuki.
6. راجع Sample Rate وAudio Device errors.
7. تأكد أن خيط التسجيل ينتهي عند الضغط على Stop.

## 5. تشخيص الصوت الخارج
1. اختر Output Device الصحيح.
2. اختبر صوت Windows خارج Tsuki.
3. جرّب TTS محليًا مستقلًا.
4. تحقق من تثبيت ملف النموذج وملف `.json` الخاص به.
5. راجع أخطاء COM على Windows.
6. تأكد من عدم تشغيل أكثر من عملية صوتية بالتزامن.
7. أظهر للمستخدم رسالة واضحة إذا فشل TTS بدل تجاهل الخطأ.

## 6. اختبار قبول صوتي
- العربية: سؤال قصير، جواب قصير، جواب طويل.
- الإنجليزية: سؤال قصير وجواب طويل.
- التبديل بين اللغتين.
- إيقاف الكلام أثناء التشغيل.
- عدم نطق Markdown والروابط ورموز الكود.
- اختبار الميكروفون مع تطبيق آخر مغلق.
- اختبار سماعة HDMI/USB/Bluetooth.

## 7. الخصوصية
- لا تسجل إلا بعد تفعيل المستخدم للميكروفون.
- وضّح متى يكون الميكروفون نشطًا.
- لا تحفظ التسجيلات افتراضيًا إذا لم تكن هناك حاجة.
- لا ترفع الصوت إلى خدمة سحابية دون موافقة واضحة.
- امسح الملفات المؤقتة بعد المعالجة.

## 8. مصادر
- faster-whisper: https://github.com/SYSTRAN/faster-whisper
- Vosk: https://alphacephei.com/vosk/
- Piper: https://github.com/rhasspy/piper
- Windows Speech documentation: https://learn.microsoft.com/en-us/uwp/api/windows.media.speechsynthesis/
