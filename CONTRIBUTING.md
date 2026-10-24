<div dir="rtl">

# طريقة العمل على المشروع

## أول مرة

1. ثبّتي **Git** و**Python 3.11** أو أحدث.
2. لو مش متعودة على الـ terminal، ثبّتي **GitHub Desktop** من desktop.github.com.
3. اعملي clone للـ repo، وجهّزي البيئة زي ما هو مكتوب في `README.md`.
4. شغّلي `pytest`. المفروض كل الـ tests تبقى passed أو skipped، ومفيش ولا واحد failed.

## كل تاسك

1. **ابدئي من `main` محدّث:** اعملي pull قبل ما تبدئي.
2. **اعملي branch جديد للتاسك**، واسمه يوضح الشغل، مثلاً:
   - `feature/aco`
   - `feature/intake-duplicates`
   - `fix/evaluation-shift-limit`
3. **اشتغلي واعملي commits صغيرة** برسائل واضحة، زي `add duplicate check in intake`.
4. **شغّلي `pytest`** قبل ما ترفعي.
5. **اعملي push للـ branch، وافتحي Pull Request** على `main`، واكتبي فيه رقم الـ issue (`Closes #12`).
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
