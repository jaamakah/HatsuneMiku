# Windows 11 and PC Operations | إدارة Windows والكمبيوتر

## 1. طريقة التفكير عند إدارة Windows
Windows نظام تشغيل يدير العمليات والذاكرة والأجهزة والتخزين والشبكات والصلاحيات. عند تنفيذ أي تغيير، حدّد أولًا:
- ما المشكلة أو الهدف؟
- هل التغيير قابل للعكس؟
- هل يحتاج صلاحيات Administrator؟
- هل يؤثر على ملفات المستخدم أو أمان الجهاز؟
- كيف نتحقق من النتيجة؟

لا تنفّذ أوامر PowerShell مجهولة المصدر أو أوامر تغيّر Registry أو الخدمات أو سياسات الحماية دون فهم أثرها ووجود نقطة استعادة مناسبة.

## 2. أدوات التشخيص الأساسية
- Task Manager: مراقبة CPU وMemory وDisk وGPU والعمليات.
- Resource Monitor: تفاصيل استخدام الموارد والقرص والشبكة.
- Device Manager: حالة تعريفات الأجهزة والأخطاء.
- Event Viewer: سجلات النظام والتطبيقات.
- Windows Security: حالة الحماية والجدار الناري.
- Settings > Windows Update: تحديثات النظام والتعريفات التي يوفرها Windows.
- PowerShell: أوامر تشخيص وإدارة نصية.

## 3. أوامر قراءة آمنة في PowerShell
```powershell
Get-ComputerInfo
Get-Process | Sort-Object CPU -Descending | Select-Object -First 10
Get-Service | Where-Object Status -eq 'Running'
Get-Volume
Get-NetIPConfiguration
Get-CimInstance Win32_VideoController
```
هذه الأوامر تعرض معلومات ولا يُفترض أن تغيّر إعدادات النظام.

## 4. إدارة البرامج
- استخدم Settings > Apps > Installed apps لإزالة البرامج المعروفة.
- راجع Publisher واسم التطبيق ومصدر التثبيت قبل تشغيل ملف غير معروف.
- لا تعتبر ظهور اسم برنامج في Start Menu دليلًا كافيًا على موثوقيته.
- لا تشغّل ملفات تنفيذية وصلتك من مصدر مجهول.
- لا تعطّل Microsoft Defender أو Firewall لتحسين الأداء.

## 5. بدء التشغيل والأداء
إذا كان بدء Windows بطيئًا:
1. افتح Task Manager > Startup apps.
2. راجع أثر كل عنصر واسم ناشره.
3. عطّل فقط البرامج الاختيارية التي تعرفها ولا تحتاج تشغيلها عند بدء النظام.
4. أعد التشغيل وقارن زمن الإقلاع.

إذا كان الجهاز بطيئًا:
1. افحص CPU وRAM وDisk في Task Manager.
2. لاحظ هل الاستهلاك مستمر أم مؤقت.
3. تحقق من مساحة القرص والتحديثات والحرارة.
4. لا تستخدم "منظفات Registry" أو سكربتات تحسين مجهولة.

## 6. الصلاحيات والملفات
- استخدم حسابًا عاديًا للمهام اليومية.
- امنح Administrator فقط عند الحاجة وبفهم الإجراء.
- لا تخزّن كلمات المرور في ملفات نصية.
- استخدم Windows Security ووسائل النسخ الاحتياطي.
- لا تفهرس مجلدات النظام أو ملفات المتصفح الحساسة في Knowledge Base.

## 7. Useful English terms
Operating System (OS), Process, Service, Driver, Device Manager, Event Viewer, Startup App, User Account Control (UAC), Administrator Privilege, File System, Restore Point.

## 8. مصادر رسمية
- Microsoft Windows support: https://support.microsoft.com/windows
- Windows developer tools: https://learn.microsoft.com/en-us/windows/dev-environment/
- PowerShell documentation: https://learn.microsoft.com/en-us/powershell/
- PowerShell 101: https://learn.microsoft.com/en-us/powershell/scripting/learn/ps101/
