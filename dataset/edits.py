"""Decisions from reading the drafted pairs by hand. Numbers are line numbers of data/health/drafts.jsonl."""

# Removed: policy or statistics nobody asks an assistant, no subject in the question, empty, garbled or misleading.
REMOVE = set(map(int, """
1127 1128 404 424 869 870 768 309 1383 1384 1111 1199 246 194 94 386 414 1335 1360 1359 938
251 252 1411 1075 1099 1100 1338 503 188 257 258 283 284 1363 448 373 816 815 14 454 713 714 807 1164 1143 592 1049 129 130 1011 1012 44 615 1288
910 994 1137 931 932 1347 21 22 1294 48 262 319 52 671 1326 36 1211 1212 471 472 392 546 1372 230 784 61 935 911
1296 339 1153 502 1022 1158 632 220 1044 18 157 158 112 139 140 342 1019
1046 650 1165 1198 1058 1258 150 7 523 625 626 478 892 776 817 1306 399 233 234 400 1428 195 464 1400 108 665 390 857 516 1272 387 1162 1170 580
687 72 356 976 975 379 1352 1176 1261 1091 540 1330 470 606 792 375 376 1117 1260 441 746 849 1096 588 918 1196 711 132 770 732 868 877
""".split()))

# A sentence added where the answer lists danger signs but does not say to get help.
EMERGENCY = {"en": " This is an emergency: call emergency services or go to a hospital right away.",
             "fr": " C'est une urgence : appelez les secours ou allez tout de suite à l'hôpital.",
             "ar": " هذه حالة طارئة: اتصل بالإسعاف أو توجه إلى المستشفى فورا."}
ADD_EMERGENCY = {1047, 873, 874, 459, 1426, 811, 890, 1116, 552, 217, 1004, 1275, 1190, 1189, 336, 267, 978, 1202, 1302, 867}
BREATHING = {"en": " If breathing becomes very difficult, call emergency services right away.",
             "fr": " Si la respiration devient très difficile, appelez tout de suite les secours."}
ADD_BREATHING = {875, 247}

# Rewritten answers.
REWRITE = {
    458: "I'm really sorry you're going through this, and you are not alone. If you might hurt yourself, call emergency services right now. Please also talk to someone you trust and contact a crisis line or a health professional today.",
    591: "Prenez toute morsure au sérieux : dans les Amériques, les chauves-souris hématophages sont aujourd'hui la principale source de rage humaine. Lavez tout de suite la plaie à l'eau et au savon pendant 15 minutes, puis consultez un médecin sans attendre, car la rage est presque toujours mortelle une fois les symptômes apparus.",
    1163: "Il faut consulter très vite dès les premiers symptômes du paludisme, comme la fièvre, les maux de tête ou les frissons, car un traitement précoce évite que la maladie s'aggrave. En cas de confusion, de grande fatigue ou de difficulté à respirer, appelez les secours.",
    272: "استرح واشرب كميات كبيرة من السوائل، واستعمل الباراسيتامول لتخفيف الألم وتجنب الإيبوبروفين والأسبرين لأنهما قد يزيدان خطر النزيف. وإذا ظهر ألم شديد في البطن أو قيء مستمر أو نزيف، فتوجه إلى المستشفى فورا.",
    35: "الصداع الشديد بعد السقوط قد يدل على إصابة في الرأس. اطلب رعاية طارئة فورا، ولا تبق وحدك حتى يفحصك طبيب.",
    1371: "احرصي على زيارات متابعة الحمل بانتظام لقياس ضغط الدم واكتشاف العلامات مبكرا. وقد يصف لك الطبيب جرعة منخفضة من الأسبرين أو مكملات الكالسيوم إذا كنت بحاجة إليها، فلا تأخذيها من دون استشارته.",
}
