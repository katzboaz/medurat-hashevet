# מערכי שיעור: מבנה הנתונים

כל שיעור הוא קובץ אחד, `lessons/data/NN.json` (01 עד 14). ממנו נבנים דף המורה, דף התלמידים, ההקרנה בכיתה, קובץ ה-PPTX והסרטון. לתיקון תוכן עורכים רק את ה-JSON.

בדיקה: `python3 lessons/tools/validate.py` (או עם מספר שיעור).

```
{
 "n": 8, "title": "", "years": "",
 "bigQuestion": "שאלה פתוחה אחת",
 "summary": "2-3 משפטים לתלמיד",
 "studentNote": "לא חובה: הודעה קצרה לתלמידים",
 "teacher": {
  "goals": ["3-4 מטרות מדידות: התלמידים יסבירו / ישוו / ינמקו"],
  "prep": ["מה להכין מראש"],
  "background": ["2-4 פסקאות רקע למורה"],
  "plan": [{"min":5,"kind":"פתיחה|סרטון|הקניה|פעילות|דיון|סיכום","title":"","teacher":"מה המורה עושה ואומר","students":"מה התלמידים עושים","slides":[1,2]}],
  "extension": {"title":"","text":"המשך לשיעור כפול, 45 דקות נוספות"},
  "factVsView": [{"fact":"עובדה מוסכמת","view":"הפרשנות של כותב הסדרה"}],
  "counterView": "העמדה החולקת במיטבה",
  "sensitive": [{"situation":"מה עלול לקרות בכיתה","response":"מה אפשר לומר או לעשות"}],
  "differentiation": {"support":"","challenge":""},
  "rubric": [{"criterion":"","full":"","partial":""}]
 },
 "slides": [{"type":"title|question|text|quote|voices|compare|timeline|task|exit","title":"","notes":"הערות למורה", ...}],
 "video": {"title":"","scenes":[{"kind":"title|year|text|quote|voices|compare|question","head":"","lines":[""],"cite":"","voice":"קריינות"}]},
 "source": {"text":"ציטוט מדויק","who":"","cite":"","intro":"הקשר במשפט-שניים","questions":[{"q":"","a":"תשובה למורה"}]},
 "activities": {
  "quiz": [{"q":"","options":["","","",""],"correct":0,"why":""}],
  "sort": {"title":"","buckets":["",""],"items":[{"text":"","bucket":0,"why":""}]},
  "order": {"title":"","items":[{"text":"","year":"1897"}]},   // רשום בסדר הכרונולוגי הנכון
  "match": {"title":"","pairs":[{"a":"","b":""}]},
  "dilemma": {"title":"","text":"","options":[{"label":"","consequence":""}],"question":""}
 },
 "classActivity": {"title":"","kind":"","minutes":15,"groups":"","instructions":[""],"cards":[{"title":"","text":""}],"debrief":""},
 "worksheet": [{"q":"","lines":4,"a":"תשובה למורה"}],
 "exit": "שאלת יציאה", "homework": "",
 "glossary": [{"term":"","def":""}],
 "sources": [""]
}
```

`studentNote` הוא שדה רשות. כשהוא קיים הוא מופיע בראש דף התלמידים, מתחת לתקציר, למשל כדי לבקש לא לפתוח את הפעילויות לפני הפעילות בכיתה. בלי השדה לא מוצג דבר.

שדות לפי סוג שקופית:
title: `sub` · question: `text` · text: `bullets` (2-4, עד 14 מילים) · quote: `quote`,`cite` ·
voices: `voices` = 3 רשומות `{"lane":"sec|trad|rel","name","line"}` · compare: `cols` = 2 רשומות `{"head","points":[2-4]}` ·
timeline: `events` = 3-6 רשומות `{"year","text"}` · task: `steps` (2-5), `minutes` · exit: `text`

סצנות בסרטון: `lines` עד 3 שורות קצרות (עד 9 מילים) ; quote: `lines` היא הציטוט, `cite` חובה ; voices: 3 שורות "שם: משפט" בסדר חילוני, מסורתי, דתי ; compare: 2 שורות.
