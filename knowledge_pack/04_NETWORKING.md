# Networking Fundamentals | أساسيات الشبكات

## 1. المفاهيم الأساسية
- IP address: عنوان منطقي لواجهة الشبكة.
- Subnet mask/prefix: يحدد جزء الشبكة وجزء المضيف.
- Default gateway: الموجّه الذي يمر عبره الاتصال إلى شبكات أخرى.
- DNS: يحوّل أسماء النطاقات إلى سجلات مثل عناوين IP.
- DHCP: يوزّع إعدادات الشبكة تلقائيًا.
- NAT: ترجمة عناوين بين شبكات.
- TCP: نقل موثوق قائم على الاتصال.
- UDP: نقل دون ضمان تسليم على مستوى البروتوكول.
- TLS: تشفير وحماية اتصال التطبيقات.

## 2. قياسات الأداء
- Bandwidth: السعة النظرية أو المتاحة للرابط.
- Throughput: معدل البيانات الفعلي.
- Latency: زمن انتقال الحزمة.
- Jitter: تغير زمن الانتقال.
- Packet loss: نسبة الحزم المفقودة.
ارتفاع Ping لا يعني بالضرورة بطء Download، والعكس صحيح.

## 3. أوامر Windows مفيدة
```powershell
ipconfig /all
ipconfig /flushdns
nslookup example.com
ping 1.1.1.1
tracert example.com
pathping example.com
Get-NetAdapter
Get-NetIPConfiguration
```
استخدمها للتشخيص فقط. `ipconfig /flushdns` يمسح ذاكرة DNS المؤقتة المحلية، ولا يغيّر إعدادات DNS لدى مزود الخدمة.

## 4. تشخيص DNS
إذا كان الاتصال بعنوان IP يعمل لكن اسم النطاق لا يعمل:
1. اختبر اسمًا معروفًا عبر `nslookup`.
2. تحقق من DNS server الظاهر في `ipconfig /all`.
3. جرّب شبكة أخرى للمقارنة.
4. لا تغيّر DNS إلا بعد فهم الإعداد الحالي وإمكانية الرجوع إليه.

## 5. Wi-Fi مقابل Ethernet
Ethernet غالبًا أكثر ثباتًا وأقل تأثرًا بالتداخل اللاسلكي. Wi-Fi يتأثر بالمسافة والجدران والتداخل والقناة والازدحام وقدرات نقطة الوصول والجهاز.

## 6. تفسير Traceroute
Traceroute يعرض القفزات التي تظهر في المسار، لكن بعض الموجهات لا ترد على رسائل التشخيص أو تحدّ من معدلها. النجوم `*` لا تثبت وحدها وجود عطل. قارن عدة اختبارات وراقب الوجهة النهائية.

## 7. أمان الشبكة المنزلية
- استخدم WPA2-AES أو WPA3 حسب دعم الأجهزة.
- غيّر كلمة مرور إدارة الراوتر الافتراضية.
- حدّث Firmware من الشركة المصنّعة.
- عطّل الإدارة عن بعد إذا لم تكن تحتاجها.
- استخدم كلمة مرور Wi-Fi قوية وفريدة.
- لا تشارك كلمة مرور الراوتر أو بيانات الدخول في سجلات الدعم.

## 8. مصادر رسمية
- Microsoft networking PowerShell: https://learn.microsoft.com/en-us/powershell/module/nettcpip/
- Cloudflare Learning Center: https://www.cloudflare.com/learning/
- Cisco Networking Basics: https://www.cisco.com/site/us/en/learn/training-certifications/training/networking.html
