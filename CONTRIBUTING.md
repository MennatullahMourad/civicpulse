<div dir="rtl">

# طريقة العمل على المشروع

## أول مرة

1. افتحي صفحة الـ repo، ودوسي الزرار الأخضر **Code** ← **Codespaces** ← **Create codespace on main**.
2. هيفتحلك VS Code جوه المتصفح، وهيثبّت المكتبات لوحده أول مرة.
3. في الـ terminal اللي تحت، اكتبي `pytest`. المفروض كل الـ tests تبقى passed أو skipped، ومفيش ولا واحد failed.
4. المرات الجاية افتحي نفس الـ codespace من **Code** ← **Codespaces**، ولما تخلصي اعمليله **Stop**.

## كل تاسك

1. **ابدئي من `main` محدّث:** `git checkout main` وبعدها `git pull`.
2. **اعملي branch جديد للتاسك:** `git checkout -b feature/intake`، والاسم يوضح الشغل.
3. **اشتغلي، وشغّلي `pytest`** قبل ما ترفعي.
4. **ارفعي:** `git add .` وبعدها `git commit -m "add duplicate check"` وبعدها `git push -u origin feature/intake`.
5. **افتحي Pull Request:** من صفحة الـ repo دوسي **Compare & pull request**، واكتبي رقم الـ issue (`Closes #12`).
6. **استني الموافقة**، وبعدها يتعمل merge.

ممنوع الرفع على `main` مباشرة.

## الملفات المشتركة

الملفات دي بيعتمد عليها المشروع كله:

- `civicpulse/models.py`
- `civicpulse/evaluation.py`
- `civicpulse/environment.py`
- `civicpulse/solvers/base.py`

أي تعديل فيها لازم يتناقش مع التيم الأول، ومحتاج موافقة اتنين على الأقل، لأنه ممكن يكسر شغل الباقيين.

## الكود

- كل function مكتوب فوقها بتاخد إيه وبترجّع إيه. التزمي بالـ signature زي ما هي.
- لو محتاجة تغيّر signature، افتحي issue الأول.
- كل function تكتبيها يكون ليها test في `tests/`.
- الوقت دايماً بالدقايق، والمكان دايماً `(lat, lon)`.
- ما تكتبيش أرقام ثابتة جوه الكود. أي رقم مكانه `config.py`.

## لو حاجة باظت

افتحي **Issue** من نوع Bug، واكتبي فيه إيه اللي حصل، وإيه اللي كان المفروض يحصل، وإزاي نكرره.

</div>
