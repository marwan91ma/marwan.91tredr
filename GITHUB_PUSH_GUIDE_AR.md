# رفع MITS V8 Alpha إلى GitHub

لم يتم رفع المشروع تلقائياً لأن حساب GitHub المتصل لا يعرض مستودع MITS، والمستودع الوحيد المتاح حالياً `20TO100K-IQ` يخص مشروعاً آخر. لا ترفع MITS داخله.

## 1) أنشئ مستودعاً مستقلاً

من GitHub أنشئ Repository جديداً باسم `MITS-V8-Alpha`. اختر Public أو Private حسب رغبتك، ولا تنشئ README أو License أو .gitignore من GitHub لأن الحزمة تحتوي هذه الملفات بالفعل.

## 2) ارفع الفرع التجريبي

بعد فك ضغط الحزمة وفتح PowerShell داخل مجلد `MITS_V8_ALPHA` نفّذ:

```powershell
git init -b v8-alpha
git add .
git status
git commit -m "MITS V8 Alpha.3 - fixed ticker and smooth page scrolling"
git remote add origin https://github.com/<YOUR-USERNAME>/MITS-V8-Alpha.git
git push -u origin v8-alpha
```

استبدل `<YOUR-USERNAME>` باسم حساب GitHub الصحيح. استخدم Git Credential Manager أو تسجيل الدخول الرسمي إلى GitHub؛ لا تضع Personal Access Token داخل أوامر محفوظة أو ملفات المشروع.

## 3) بعد الرفع

أرسل رابط المستودع. يمكن بعد ذلك مراجعة الملفات المنشورة والتحقق من الفرع والالتزام (commit)، ثم متابعة التطوير على فرع مستقل وفتح Pull Request عند الحاجة.

## قبل الرفع

- `.env` وملفات قواعد البيانات والسجلات ومجلد `.venv` مستثناة من Git عبر `.gitignore`.
- لا تضف مفاتيح API أو Access Tokens إلى الملفات.
- ارفع بيانات CSV التجريبية بعد التأكد من أنها لا تحتوي بيانات حساب أو معلومات خاصة.
