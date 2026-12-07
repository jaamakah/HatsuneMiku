# PC Hardware and Performance | عتاد الكمبيوتر والأداء

## 1. CPU
المعالج ينفذ تعليمات البرامج. قارن بين:
- Architecture وGeneration.
- Core count وThread count.
- Single-core وMulti-core performance.
- Power limits وCooling.
- Motherboard socket/chipset compatibility.

لا يكفي اسم i5 أو i7 لتحديد الأداء؛ الجيل والطراز والاستهلاك والتبريد مهمة.

## 2. GPU
معالج الرسوميات ينفذ الرسوم والحوسبة المتوازية.
- VRAM: ذاكرة الرسوميات.
- CUDA cores أو وحدات المعالجة حسب المعمارية.
- GPU utilization: مدى انشغال المعالج.
- Power limit وTemperature وClock.
- Driver version.

في تشغيل النماذج المحلية، VRAM وسعة النموذج والـ context والـ quantization عوامل مؤثرة. إذا لم تتسع الأوزان والـ KV cache في VRAM فقد يحدث Offload إلى RAM أو CPU ويقل الأداء.

## 3. RAM
RAM ذاكرة عمل مؤقتة. امتلاؤها قد يسبب Paging إلى القرص وبطئًا. افحص:
- Capacity.
- Speed.
- Dual-channel configuration.
- Memory usage أثناء المهمة.
- توافق الذاكرة مع اللوحة الأم والمعالج.

## 4. Storage
- HDD: أقراص ميكانيكية، مناسبة للتخزين الكبير لكن أبطأ في الوصول العشوائي.
- SATA SSD: أسرع من HDD.
- NVMe SSD: يستخدم PCIe غالبًا ويقدم سرعات أعلى حسب الجيل والطراز.
افحص صحة القرص وحرارته ومساحته الحرة عبر أدوات الشركة المصنّعة.

## 5. الحرارة والطاقة
ارتفاع الحرارة قد يؤدي إلى Thermal throttling. افحص درجات الحرارة أثناء الحمل، وتأكد من تدفق الهواء ونظافة المراوح وثبات التوصيلات. لا تفتح مزود الطاقة PSU؛ اترك صيانته لفني مؤهل.

## 6. Bottleneck
عنق الزجاجة هو الجزء الذي يحد الأداء في حمل معين. قد يكون CPU أو GPU أو RAM أو Storage أو Network أو إعدادات اللعبة. يجب قياس الاستخدام والحرارة والإطارات بدل التخمين.

## 7. اختيار نموذج محلي
تقدير الملاءمة يعتمد على:
- عدد المعلمات وحجم الأوزان بعد Quantization.
- طول Context.
- VRAM المتاحة فعليًا.
- RAM المتاحة.
- سرعة توليد الرموز.
- جودة المهمة واللغة.
ابدأ بنموذج صغير مناسب ثم اختبره على مهام واقعية. لا توجد قاعدة تضمن أن كل نموذج بحجم معين سيعمل بسلاسة على كل جهاز.

## 8. مصادر
- NVIDIA CUDA documentation: https://docs.nvidia.com/cuda/
- Microsoft DirectX developer documentation: https://learn.microsoft.com/en-us/windows/win32/direct3d
- Crucial memory basics: https://www.crucial.com/articles/about-memory
- Samsung SSD support: https://www.samsung.com/semiconductor/minisite/ssd/support/
