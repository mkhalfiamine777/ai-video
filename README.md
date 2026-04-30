# AI Video Generator (Skill Creator) 🎬

ברוّحبك في مشروع **AI Video Generator**، منصة إنتاج سينمائي هجينة (Hybrid Polyglot Platform) تعتمد على الذكاء الاصطناعي لتوليد مقاطع فيديو سينمائية طويلة (تصل لـ 6 دقائق وأكثر)، مصممة لتعمل بذكاء بين السحابة (Cloud) والأجهزة المحلية (Local GPUs).

---

## 🏗️ التصميم المعماري للمشروع (Architecture)

نظراً لقيود الأجهزة المحلية (يستهدف أجهزة بـ4GB VRAM) وتطلعاً ليكون منصة تجارية (SaaS) في المستقبل، تم تبني **معمارية خدمات مصغرة متعددة اللغات (Polyglot Microservices)** كالتالي:

1. **الواجهة الأمامية السحابية (Frontend):** مبنية بـ `React / JavaScript`. توفر لوحة تحكم يمكن الوصول إليها من الهاتف أو الكمبيوتر.
2. **الخادم السحابي الذكي (Backend):** مبني بـ `Go (Golang)` لمرونته وسرعته القصوى بالتعامل مع المستخدمين وقواعد البيانات بأقل استهلاك للذاكرة. يتم استضافته على **Railway**.
3. **محرك الإنتاج المحلي/السحابي (AI Engine):** مبني بـ `Python` للتعامل المباشر مع PyTorch ونماذج توليد الفيديو (LTX-Video / Wan 2.1).

---

## 📑 الوثائق والتقارير المرجعية

للحصول على فهم أعمق لكل قرار فني، رجاءً راجع مجلد `reports/` الذي يحتوي على توثيق كامل لجميع نقاشاتنا، تقييماتنا، وخططنا:

* [سجل القرارات المعمارية والخريطة](reports/2026-04-21_05-33_master_architecture_decisions.md) **(الأهم)**
* [شرح الإصلاحات التقنية لبيئة Windows](reports/2026-04-20_23-03_fixes_explanation.md)
* [تقرير الجدوى التجارية وتحليل التكاليف](reports/2026-04-21_04-47_commercial_feasibility.md)
* [تقييم الأجهزة المحلية وخطة الـ 4GB VRAM](reports/2026-04-21_04-27_system_specifications.md)
* [تقييم الجدوى لإنتاج 6 دقائق فيديو وتوزيع الأعباء](reports/2026-04-20_23-31_feasibility_assessment.md)
* [نظرة تقنية شاملة لمعمارية أداة Skill Creator](reports/2026-04-20_23-08_project_technical_overview.md)
* [مراجعة وتطوير الوكلاء - Grader & Generate Review](reports/2026-04-20_22-51_grader_and_review_report.md)
* [تحليل حوار إيثيرا — استنتاجات NVENC و Lightbox](reports/2026-04-21_07-04_ethera_dialogue_analysis.md)
* [تحليل تقرير المهندس المساعد — Blueprint الكامل](reports/2026-04-21_09-34_engineer_skill_analysis.md)
* [تقرير إعداد بيئة بايثون المعزولة (استكشاف الأخطاء وأداة uv)](reports/2026-04-22_18-38_python_uv_setup_report.md)

---

## ☁️ التشغيل السحابي عبر Google Colab

إذا كنت لا تملك GPU محلياً قوياً، يمكنك تشغيل محرك الإنتاج (AI Engine) مجاناً عبر Google Colab باستخدام كرت شاشة **T4 GPU**:

1.  افتح [Google Colab](https://colab.research.google.com) وأنشئ `New Notebook`.
2.  قم بتغيير نوع التشغيل إلى **T4 GPU** من قائمة `Runtime -> Change runtime type`.
3.  قم برفع مجلد `backend/` وملف `requirements.txt` إلى القائمة الجانبية (Files).
4.  نفذ الكود التالي للحصول على رابط خارجي (**localtunnel**):

```python
# تثبيت المتطلبات وقفل نفق الاتصال
!pip install -r requirements.txt
!npm install -g localtunnel

import threading, os, time
threading.Thread(target=lambda: os.system("uvicorn backend.main:app --host 0.0.0.0 --port 8765"), daemon=True).start()
time.sleep(5)
!npx localtunnel --port 8765
```

5.  انسخ الرابط الناتج وضعه في متغير `BACKEND_URL` داخل ملف `frontend/src/App.jsx`.

---

## 🚀 خطة التنفيذ الحالية (Roadmap)

نحن الآن في صدد إنهاء **[المرحلة 0]** والتي تتضمن:

* إصلاح توافق أوامر `generate_review.py` للعمل بسلاسة على بيئة Windows.
* تصحيح التراتبية المنطقية لملف إرشادات الوكيل `grader.md`.
* إنشاء هيكل المجلدات (`backend/`, `cloud/`, `frontend/`) ونقل الأكواد من Blueprint المهندس.
* بناء جسر الاتصال السحابي (Worker Bridge) لربط الموارد المحلية بسيرفر الـ Go.

*(تفاصيل خطة التنفيذ المصدقة متوفرة في `implementation_plan.md`)*
*(الذاكرة التراكمية: `histoir-a.md`)*
