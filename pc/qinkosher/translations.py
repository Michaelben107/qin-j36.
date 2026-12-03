"""Traductions : clé = texte français, valeurs = anglais et hébreu.

Le Gardien s'appelle « Guardian » en anglais et « השומר » en hébreu.
Un test vérifie que chaque texte de l'interface a bien ses deux traductions.
"""

T = {}


def _(fr, en, he):
    T[fr] = {"en": en, "he": he}


# ------------------------------------------------------------------ fenêtre, barre latérale
_("Qin J36 – Gardien", "Qin J36 – Guardian", "Qin J36 – השומר")
_("Contrôle du téléphone", "Phone control", "ניהול הטלפון")
_("Applications", "Apps", "אפליקציות")
_("Installation", "Setup", "התקנה")
_("Sécurité", "Security", "אבטחה")
_("Profils", "Profiles", "פרופילים")
_("Gardien {v}", "Guardian {v}", "השומר {v}")
_("Appli PC {v}", "PC app {v}", "תוכנת מחשב {v}")
_("Langue", "Language", "שפה")

# sceau
_("Téléphone protégé", "Phone protected", "הטלפון מוגן")
_("Téléphone protégé\n(débranché)", "Phone protected\n(unplugged)", "הטלפון מוגן\n(מנותק)")
_("Maintenance ouverte", "Maintenance open", "מצב תחזוקה פתוח")
_("Pas encore verrouillé", "Not locked yet", "עדיין לא נעול")
_("Gardien absent", "Guardian not installed", "השומר לא מותקן")
_("Autorisez ce PC sur le téléphone", "Allow this PC on the phone", "אשרו את המחשב בטלפון")
_("Téléphone en veille", "Phone asleep", "הטלפון במצב שינה")
_("Aucun téléphone branché", "No phone connected", "אין טלפון מחובר")

# ------------------------------------------------------------------ Applications
_("Actualiser (F5)", "Refresh (F5)", "רענון (F5)")
_("Ajouter des applis", "Add apps", "הוספת אפליקציות")
_("Verrouiller maintenant", "Lock now", "לנעול עכשיו")
_("Rechercher une appli", "Search apps", "חיפוש אפליקציה")
_("Toutes", "All", "הכול")
_("Visibles", "Visible", "גלויות")
_("Cachées", "Hidden", "מוסתרות")
_("Navigateurs", "Browsers", "דפדפנים")
_("Visibles  {n}", "Visible  {n}", "גלויות  {n}")
_("Cachées  {n}", "Hidden  {n}", "מוסתרות  {n}")
_("Navigateurs  {n}", "Browsers  {n}", "דפדפנים  {n}")
_("Aucune appli ne correspond.", "No app matches.", "אין אפליקציה מתאימה.")
_("Aller à l'installation", "Go to setup", "מעבר להתקנה")
_("{vis} visibles sur le téléphone, {hid} cachées", "{vis} visible on the phone, {hid} hidden",
  "{vis} גלויות בטלפון, {hid} מוסתרות")
_("Navigateur", "Browser", "דפדפן")
_("Ajoutée", "Added", "נוספה")
_("Toujours visible", "Always visible", "תמיד גלויה")
_("Visible sur le téléphone", "Visible on the phone", "גלויה בטלפון")
_("Caché sur le téléphone", "Hidden on the phone", "מוסתרת בטלפון")
_("{name} est visible sur le téléphone.", "{name} is now visible on the phone.", "{name} גלויה עכשיו בטלפון.")
_("{name} est caché sur le téléphone.", "{name} is now hidden on the phone.", "{name} מוסתרת עכשיו בטלפון.")
_("{n} appli installée et rendue visible.", "{n} app installed and made visible.",
  "{n} אפליקציה הותקנה והוצגה.")
_("{n} applis installées et rendues visibles.", "{n} apps installed and made visible.",
  "{n} אפליקציות הותקנו והוצגו.")
_("Préparation…", "Preparing…", "מכין…")
_("Choisir des applis", "Choose apps", "בחירת אפליקציות")
_("Applis Android (*.apk *.xapk *.apks *.apkm)", "Android apps (*.apk *.xapk *.apks *.apkm)",
  "אפליקציות אנדרואיד (*.apk *.xapk *.apks *.apkm)")
_("Branchez un téléphone protégé par le Gardien (ou en maintenance) pour ajouter des applis.",
  "Connect a phone protected by the Guardian (or in maintenance) to add apps.",
  "חברו טלפון שמוגן על ידי השומר (או במצב תחזוקה) כדי להוסיף אפליקציות.")

# écrans vides
_("Autorisez cet ordinateur", "Allow this computer", "אשרו את המחשב הזה")
_("Sur l'écran du téléphone, appuyez sur Autoriser. Cochez « Toujours autoriser depuis cet ordinateur » pour ne "
  "plus avoir à le refaire.",
  "On the phone screen, tap Allow. Tick “Always allow from this computer” so you don't have to do it again.",
  "במסך הטלפון לחצו על „אישור”. סמנו „תמיד לאשר ממחשב זה” כדי לא לחזור על זה.")
_("Le téléphone ne répond pas", "The phone isn't responding", "הטלפון לא מגיב")
_("Déverrouillez son écran, puis débranchez et rebranchez le câble.",
  "Unlock its screen, then unplug and plug the cable back in.",
  "בטלו את נעילת המסך, ואז נתקו וחברו שוב את הכבל.")
_("Le Gardien n'est pas encore installé", "The Guardian isn't installed yet", "השומר עדיין לא מותקן")
_("Suivez l'installation pour protéger ce téléphone. Elle prend deux minutes.",
  "Follow the setup to protect this phone. It takes two minutes.",
  "עקבו אחרי ההתקנה כדי להגן על הטלפון. זה לוקח שתי דקות.")
_("Pour le modifier : ouvrez l'appli Gardien sur le téléphone, tapez le PIN, activez le débogage USB et "
  "rebranchez-le.",
  "To change it: open the Guardian app on the phone, enter the PIN, turn on USB debugging and plug it back in.",
  "כדי לשנות: פתחו את אפליקציית השומר בטלפון, הקלידו את הקוד, הפעילו ניפוי באגים ב-USB וחברו שוב.")
_("Branchez le Qin J36", "Connect the Qin J36", "חברו את ה-Qin J36")
_("Avec un câble USB, débogage USB activé. Si le téléphone est déjà protégé, ouvrez d'abord l'appli Gardien "
  "sur le téléphone et tapez le PIN.",
  "With a USB cable and USB debugging on. If the phone is already protected, first open the Guardian app on "
  "the phone and enter the PIN.",
  "בכבל USB, עם ניפוי באגים ב-USB מופעל. אם הטלפון כבר מוגן, פתחו קודם את אפליקציית השומר בטלפון והקלידו את הקוד.")

# bannière
_("Maintenance ouverte encore {t}. Vos changements sont appliqués tout de suite ; verrouillez quand vous avez "
  "fini.",
  "Maintenance open for {t} more. Your changes apply right away; lock when you're done.",
  "מצב תחזוקה פתוח עוד {t}. השינויים חלים מיד; נעלו כשתסיימו.")
_("Le téléphone n'est pas encore verrouillé : n'importe qui peut encore le modifier.",
  "The phone isn't locked yet: anyone can still change it.",
  "הטלפון עדיין לא נעול: כל אחד עדיין יכול לשנות אותו.")
_("Téléphone verrouillé : entrez le PIN dans l'appli Gardien du téléphone pour faire des changements.",
  "Phone locked: enter the PIN in the Guardian app on the phone to make changes.",
  "הטלפון נעול: הקלידו את הקוד באפליקציית השומר בטלפון כדי לבצע שינויים.")
_("Le Gardien signale un problème : {e}", "The Guardian reports a problem: {e}", "השומר מדווח על בעיה: {e}")

# ------------------------------------------------------------------ Installation
_("Préparer un Qin J36 neuf. Chaque étape se coche toute seule.",
  "Set up a new Qin J36. Each step ticks itself off.",
  "הכנת Qin J36 חדש. כל שלב מסומן מעצמו.")
_("Préparer le téléphone", "Prepare the phone", "הכנת הטלפון")
_("Réinitialisez-le sans ajouter de compte Google. Activez le débogage USB : Paramètres, À propos, appuyez 7 "
  "fois sur Numéro de version, puis Options pour les développeurs. Branchez-le et acceptez l'autorisation sur "
  "l'écran.",
  "Factory reset it without adding a Google account. Turn on USB debugging: Settings, About phone, tap Build "
  "number 7 times, then Developer options. Plug it in and accept the prompt on the screen.",
  "אפסו אותו בלי להוסיף חשבון Google. הפעילו ניפוי באגים ב-USB: הגדרות, מידע על הטלפון, לחצו 7 פעמים על "
  "„מספר גרסה”, ואז אפשרויות למפתחים. חברו אותו ואשרו את הבקשה במסך.")
_("Installer le Gardien", "Install the Guardian", "התקנת השומר")
_("Réinstaller le Gardien", "Reinstall the Guardian", "התקנה מחדש של השומר")
_("Il devient propriétaire du téléphone, cache les navigateurs et toutes les applis non autorisées. Vous "
  "choisirez le code PIN.",
  "It becomes the phone's owner and hides browsers and every app that isn't allowed. You'll choose the PIN.",
  "הוא הופך לבעלים של הטלפון ומסתיר דפדפנים וכל אפליקציה לא מאושרת. תבחרו קוד PIN.")
_("Choisir les applis visibles", "Choose the visible apps", "בחירת האפליקציות הגלויות")
_("Par défaut : téléphone, SMS, contacts, appareil photo, galerie, Waze, Gmail, WhatsApp. Ajustez dans "
  "Applications.",
  "By default: phone, SMS, contacts, camera, gallery, Waze, Gmail, WhatsApp. Adjust them in Apps.",
  "ברירת מחדל: טלפון, הודעות, אנשי קשר, מצלמה, גלריה, Waze, Gmail, WhatsApp. אפשר לשנות במסך אפליקציות.")
_("Ouvrir la liste des applis", "Open the app list", "פתיחת רשימת האפליקציות")
_("Connecter les comptes", "Sign in to accounts", "התחברות לחשבונות")
_("Sur le téléphone, connectez Gmail, WhatsApp et Waze maintenant. Après le verrouillage, il faudra le PIN "
  "pour le faire.",
  "On the phone, sign in to Gmail, WhatsApp and Waze now. After locking, you'll need the PIN to do it.",
  "בטלפון, התחברו עכשיו ל-Gmail, ל-WhatsApp ול-Waze. אחרי הנעילה יידרש הקוד כדי לעשות זאת.")
_("Verrouiller", "Lock", "נעילה")
_("Bloque l'installation d'applis, le mode développeur et la réinitialisation.",
  "Blocks installing apps, developer mode and factory reset.",
  "חוסם התקנת אפליקציות, מצב מפתחים ואיפוס.")
_("Verrouiller le téléphone", "Lock the phone", "נעילת הטלפון")
_("Branchez d'abord le téléphone (étape 1).", "Connect the phone first (step 1).", "חברו קודם את הטלפון (שלב 1).")
_("gardien.apk est introuvable à côté de QinKosher.exe.", "gardien.apk can't be found next to QinKosher.exe.",
  "הקובץ gardien.apk לא נמצא ליד QinKosher.exe.")
_("Gardien installé. Vérifiez les applis visibles, puis verrouillez.",
  "Guardian installed. Check the visible apps, then lock.",
  "השומר הותקן. בדקו את האפליקציות הגלויות ואז נעלו.")

# ------------------------------------------------------------------ Sécurité
_("Le code PIN et le verrouillage du téléphone.", "The PIN and locking the phone.", "קוד ה-PIN ונעילת הטלפון.")
_("Code PIN", "PIN", "קוד PIN")
_("Changer le code PIN", "Change the PIN", "שינוי קוד ה-PIN")
_("Sur le téléphone, l'appli Gardien demande ce code pour ouvrir 10 minutes de modifications. Après 5 erreurs, "
  "elle se bloque 5 minutes.",
  "On the phone, the Guardian app asks for this code to open 10 minutes of changes. After 5 wrong tries it "
  "locks for 5 minutes.",
  "בטלפון, אפליקציית השומר מבקשת את הקוד הזה כדי לפתוח 10 דקות של שינויים. אחרי 5 טעויות היא ננעלת ל-5 דקות.")
_("Verrouillage", "Locking", "נעילה")
_("Une fois verrouillé, le téléphone refuse toute modification et ne parle plus au PC. Pour changer quelque "
  "chose : ouvrez l'appli Gardien sur le téléphone, tapez le PIN, activez le débogage USB et rebranchez-le. "
  "Tout se reverrouille seul après 10 minutes.",
  "Once locked, the phone refuses any change and stops talking to the PC. To change something: open the "
  "Guardian app on the phone, enter the PIN, turn on USB debugging and plug it back in. Everything locks again "
  "by itself after 10 minutes.",
  "אחרי הנעילה הטלפון מסרב לכל שינוי ומפסיק לתקשר עם המחשב. כדי לשנות משהו: פתחו את אפליקציית השומר "
  "בטלפון, הקלידו את הקוד, הפעילו ניפוי באגים ב-USB וחברו שוב. הכול ננעל מחדש מעצמו אחרי 10 דקות.")
_("Ce que le Gardien bloque", "What the Guardian blocks", "מה השומר חוסם")
_("Les navigateurs : les liens web ne s'ouvrent pas, même depuis un mail ou WhatsApp",
  "Browsers: web links don't open, even from an email or WhatsApp",
  "דפדפנים: קישורים לא נפתחים, גם לא ממייל או מ-WhatsApp")
_("L'installation d'applis depuis le téléphone", "Installing apps from the phone", "התקנת אפליקציות מהטלפון")
_("La désinstallation des applis et l'effacement de leurs données", "Uninstalling apps and clearing their data",
  "הסרת אפליקציות ומחיקת הנתונים שלהן")
_("Le mode développeur et le débogage USB", "Developer mode and USB debugging", "מצב מפתחים וניפוי באגים ב-USB")
_("La réinitialisation depuis les paramètres", "Factory reset from settings", "איפוס מההגדרות")
_("Le mode sans échec et l'ajout d'utilisateurs", "Safe mode and adding users", "מצב בטוח והוספת משתמשים")
_("Rapport de diagnostic", "Diagnostic report", "דוח אבחון")
_("Enregistre dans un fichier les informations techniques du téléphone branché (appli Téléphone, clavier, "
  "capteurs, applis). Utile pour comprendre un problème.",
  "Saves the connected phone's technical details to a file (phone app, keypad, sensors, apps). Useful to "
  "understand a problem.",
  "שומר לקובץ את הפרטים הטכניים של הטלפון המחובר (אפליקציית טלפון, מקלדת, חיישנים, אפליקציות). שימושי "
  "להבנת בעיה.")
_("Créer le rapport…", "Create report…", "יצירת דוח…")
_("Enregistrer le rapport", "Save the report", "שמירת הדוח")
_("Texte (*.txt)", "Text (*.txt)", "טקסט (*.txt)")
_("Branchez d'abord le téléphone.", "Connect the phone first.", "חברו קודם את הטלפון.")
_("Rapport enregistré : {f}", "Report saved: {f}", "הדוח נשמר: {f}")
_("Code PIN changé.", "PIN changed.", "קוד ה-PIN שונה.")
_("Nouveau code PIN", "New PIN", "קוד PIN חדש")
_("Choisir le code PIN", "Choose the PIN", "בחירת קוד PIN")
_("Verrouiller le téléphone ?", "Lock the phone?", "לנעול את הטלפון?")
_("Après le verrouillage, ce PC ne pourra plus modifier le téléphone sans le PIN. Vérifiez que Gmail, WhatsApp "
  "et Waze sont connectés et que vous avez noté le PIN.",
  "After locking, this PC can't change the phone without the PIN. Check that Gmail, WhatsApp and Waze are "
  "signed in and that you've written down the PIN.",
  "אחרי הנעילה המחשב לא יוכל לשנות את הטלפון בלי הקוד. ודאו ש-Gmail, WhatsApp ו-Waze מחוברים ושרשמתם את הקוד.")
_("Téléphone verrouillé.", "Phone locked.", "הטלפון ננעל.")

# ------------------------------------------------------------------ Profils
_("Enregistrez une liste d'applis pour préparer d'autres téléphones à l'identique.",
  "Save a list of apps to set up other phones exactly the same way.",
  "שמרו רשימת אפליקציות כדי להכין טלפונים נוספים בדיוק באותו אופן.")
_("Enregistrer la liste actuelle", "Save the current list", "שמירת הרשימה הנוכחית")
_("Crée un fichier avec les applis visibles de ce téléphone.", "Creates a file with this phone's visible apps.",
  "יוצר קובץ עם האפליקציות הגלויות בטלפון הזה.")
_("Enregistrer…", "Save…", "שמירה…")
_("Appliquer un profil", "Apply a profile", "החלת פרופיל")
_("Rend visibles exactement les applis du fichier et cache tout le reste.",
  "Shows exactly the apps in the file and hides everything else.",
  "מציג בדיוק את האפליקציות שבקובץ ומסתיר את כל השאר.")
_("Choisir un fichier…", "Choose a file…", "בחירת קובץ…")
_("Revenir à la liste de départ", "Back to the default list", "חזרה לרשימת ברירת המחדל")
_("Téléphone, SMS, contacts, appareil photo, galerie, horloge, calculatrice, Waze, Gmail et WhatsApp.",
  "Phone, SMS, contacts, camera, gallery, clock, calculator, Waze, Gmail and WhatsApp.",
  "טלפון, הודעות, אנשי קשר, מצלמה, גלריה, שעון, מחשבון, Waze, Gmail ו-WhatsApp.")
_("Rétablir", "Restore", "שחזור")
_("Revenir à la liste de départ ?", "Back to the default list?", "לחזור לרשימת ברירת המחדל?")
_("Les applis ajoutées à la main seront cachées (pas supprimées).",
  "Apps you added by hand will be hidden (not deleted).",
  "אפליקציות שהוספתם ידנית יוסתרו (לא יימחקו).")
_("Liste de départ rétablie.", "Default list restored.", "רשימת ברירת המחדל שוחזרה.")
_("Enregistrer le profil", "Save the profile", "שמירת הפרופיל")
_("Profil (*.json)", "Profile (*.json)", "פרופיל (*.json)")
_("Profil enregistré : {n} applis.", "Profile saved: {n} apps.", "הפרופיל נשמר: {n} אפליקציות.")
_("Profil appliqué : {n} applis autorisées.", "Profile applied: {n} apps allowed.",
  "הפרופיל הוחל: {n} אפליקציות מאושרות.")
_("Impossible d'enregistrer : {e}", "Couldn't save: {e}", "השמירה נכשלה: {e}")

# ------------------------------------------------------------------ dialogues
_("Annuler", "Cancel", "ביטול")
_("De 4 à 12 chiffres. Ce code ouvre 10 minutes de modifications depuis l'appli Gardien du téléphone. Notez-le.",
  "4 to 12 digits. This code opens 10 minutes of changes from the Guardian app on the phone. Write it down.",
  "4 עד 12 ספרות. הקוד הזה פותח 10 דקות של שינויים מאפליקציית השומר בטלפון. רשמו אותו.")
_("Retapez le code", "Type the code again", "הקלידו את הקוד שוב")
_("Enregistrer le PIN", "Save the PIN", "שמירת הקוד")
_("Au moins 4 chiffres.", "At least 4 digits.", "לפחות 4 ספרות.")
_("Les deux codes sont différents.", "The two codes don't match.", "שני הקודים שונים.")

# ------------------------------------------------------------------ messages du Gardien / erreurs
_("Erreur inattendue : {e}", "Unexpected error: {e}", "שגיאה לא צפויה: {e}")
_("Installation bloquée : le téléphone est verrouillé. Entrez le PIN dans l'appli Gardien.",
  "Install blocked: the phone is locked. Enter the PIN in the Guardian app.",
  "ההתקנה נחסמה: הטלפון נעול. הקלידו את הקוד באפליקציית השומר.")
_("Une version plus récente de cette appli est déjà installée.",
  "A newer version of this app is already installed.", "גרסה חדשה יותר של האפליקציה כבר מותקנת.")
_("Signature différente de la version installée : il faut d'abord la désinstaller.",
  "Different signature from the installed version: uninstall it first.",
  "חתימה שונה מהגרסה המותקנת: יש להסיר אותה קודם.")
_("Cette appli n'est pas faite pour le processeur de ce téléphone.",
  "This app isn't made for this phone's processor.", "האפליקציה הזאת לא מתאימה למעבד של הטלפון.")
_("Cette appli demande une version d'Android plus récente.", "This app needs a newer Android version.",
  "האפליקציה הזאת דורשת גרסת אנדרואיד חדשה יותר.")
_("Cette appli est trop ancienne pour Android 13.", "This app is too old for this Android version.",
  "האפליקציה הזאת ישנה מדי לגרסת האנדרואיד הזאת.")
_("Plus assez d'espace sur le téléphone.", "Not enough space on the phone.", "אין מספיק מקום בטלפון.")
_("Fichier invalide : ce n'est pas une appli Android lisible.", "Invalid file: not a readable Android app.",
  "קובץ לא תקין: זו לא אפליקציית אנדרואיד קריאה.")
_("Appli incomplète : utilisez le fichier .xapk / .apks complet.",
  "Incomplete app: use the full .xapk / .apks file.", "אפליקציה חלקית: השתמשו בקובץ ‎.xapk / .apks המלא.")
_("Le téléphone ne répond pas (délai dépassé).", "The phone isn't responding (timed out).",
  "הטלפון לא מגיב (תם הזמן).")
_("Téléphone déconnecté pendant l'installation.", "Phone disconnected during the install.",
  "הטלפון התנתק במהלך ההתקנה.")
_("Échec : {d}", "Failed: {d}", "נכשל: {d}")
_("erreur inconnue", "unknown error", "שגיאה לא ידועה")
_("Des comptes (Google ou autre) existent sur le téléphone. Supprimez-les dans Paramètres > Comptes, ou "
  "réinitialisez le téléphone.",
  "There are accounts (Google or other) on the phone. Remove them in Settings > Accounts, or factory reset "
  "the phone.",
  "קיימים חשבונות (Google או אחרים) בטלפון. הסירו אותם בהגדרות > חשבונות, או אפסו את הטלפון.")
_("Plusieurs utilisateurs existent sur le téléphone : réinitialisez-le.",
  "There are several users on the phone: factory reset it.", "יש כמה משתמשים בטלפון: אפסו אותו.")
_("Un autre propriétaire est déjà installé sur ce téléphone : réinitialisez-le.",
  "Another owner app is already set on this phone: factory reset it.",
  "אפליקציית בעלים אחרת כבר מוגדרת בטלפון: אפסו אותו.")
_("Le Gardien n'est pas correctement installé. Réessayez.", "The Guardian isn't installed properly. Try again.",
  "השומר לא הותקן כראוי. נסו שוב.")
_("Impossible de rendre le Gardien propriétaire : {d}", "Couldn't make the Guardian the owner: {d}",
  "לא ניתן להפוך את השומר לבעלים: {d}")
_("pas de réponse", "no response", "אין תגובה")
_("Nom d'appli invalide : {p}", "Invalid app name: {p}", "שם אפליקציה לא תקין: {p}")
_("Le téléphone ne répond pas. Vérifiez le câble et le débogage USB.",
  "The phone isn't responding. Check the cable and USB debugging.",
  "הטלפון לא מגיב. בדקו את הכבל ואת ניפוי הבאגים ב-USB.")
_("Le Gardien n'est pas installé sur ce téléphone.", "The Guardian isn't installed on this phone.",
  "השומר לא מותקן בטלפון הזה.")
_("Réponse illisible du Gardien : {e}", "Unreadable answer from the Guardian: {e}", "תשובה לא קריאה מהשומר: {e}")
_("Le PIN doit contenir de 4 à 12 chiffres.", "The PIN must have 4 to 12 digits.", "הקוד חייב להכיל 4 עד 12 ספרות.")
_("Installation du Gardien…", "Installing the Guardian…", "מתקין את השומר…")
_("Le Gardien devient propriétaire du téléphone…", "Making the Guardian the phone's owner…",
  "השומר הופך לבעלים של הטלפון…")
_("Enregistrement du code PIN…", "Saving the PIN…", "שומר את הקוד…")
_("Application de la liste par défaut…", "Applying the default list…", "מחיל את רשימת ברירת המחדל…")
_("Activation des touches pendant les appels…", "Turning on keys during calls…", "מפעיל מקשים בזמן שיחה…")
_("Activation des notifications discrètes…", "Turning on discreet notifications…", "מפעיל התראות דיסקרטיות…")
_("Vérification…", "Checking…", "בודק…")
_("Terminé ✓", "Done ✓", "הסתיים ✓")
_("Terminé", "Done", "הסתיים")
_("La vérification a échoué : le Gardien n'est pas actif.", "The check failed: the Guardian isn't active.",
  "הבדיקה נכשלה: השומר לא פעיל.")
_("Installation de {name}…", "Installing {name}…", "מתקין את {name}…")
_("Autorisation des nouvelles applis…", "Allowing the new apps…", "מאשר את האפליקציות החדשות…")
_("Fichier introuvable.", "File not found.", "הקובץ לא נמצא.")
_("Aucune appli trouvée dans ce fichier.", "No app found in this file.", "לא נמצאה אפליקציה בקובץ.")
_("Fichier groupé illisible (peut-être chiffré).", "Unreadable bundle file (maybe encrypted).",
  "קובץ חבילה לא קריא (אולי מוצפן).")
_("Le téléphone est verrouillé : entrez le PIN dans l'appli Gardien, puis réessayez.",
  "The phone is locked: enter the PIN in the Guardian app, then try again.",
  "הטלפון נעול: הקלידו את הקוד באפליקציית השומר ונסו שוב.")
_("Le Gardien n'est pas encore propriétaire du téléphone : lancez la première installation.",
  "The Guardian isn't the phone's owner yet: run the first setup.",
  "השומר עדיין לא הבעלים של הטלפון: הפעילו את ההתקנה הראשונה.")
_("Définissez d'abord un code PIN.", "Set a PIN first.", "הגדירו קודם קוד PIN.")
_("Profil illisible : {e}", "Unreadable profile: {e}", "פרופיל לא קריא: {e}")
_("Ce fichier n'est pas un profil Qin.", "This file isn't a Qin profile.", "הקובץ הזה אינו פרופיל Qin.")
_("Le profil est vide.", "The profile is empty.", "הפרופיל ריק.")

# ------------------------------------------------------------------ Discrétion
_("Discrétion", "Discretion", "דיסקרטיות")
_("Rendre une appli invisible : son icône n'apparaît plus, mais elle continue de recevoir ses messages.",
  "Make an app invisible: its icon is gone, but it keeps receiving its messages.",
  "להפוך אפליקציה לבלתי נראית: הסמל נעלם, אבל היא ממשיכה לקבל הודעות.")
_("Comment ça marche", "How it works", "איך זה עובד")
_("Une appli discrète est cachée de l'écran d'accueil et ses notifications deviennent neutres (« Nouveau "
  "message », sans nom ni contenu). Elle marche normalement ; on y accède en touchant le cadenas de l'écran "
  "d'accueil et en tapant le code PIN.",
  "A discreet app is hidden from the home screen and its notifications become neutral (“New message”, no name "
  "or content). It works normally; you reach it by tapping the lock on the home screen and entering the PIN.",
  "אפליקציה דיסקרטית מוסתרת ממסך הבית וההתראות שלה הופכות נייטרליות („הודעה חדשה”, בלי שם ובלי תוכן). היא "
  "עובדת רגיל; מגיעים אליה בלחיצה על המנעול במסך הבית והקלדת הקוד.")
_("Dès qu'au moins une appli est discrète, l'écran d'accueil du Gardien remplace celui du téléphone (c'est ce "
  "qui permet de cacher l'icône).",
  "As soon as at least one app is discreet, the Guardian's home screen replaces the phone's (that's what lets "
  "it hide the icon).",
  "ברגע שלפחות אפליקציה אחת דיסקרטית, מסך הבית של השומר מחליף את זה של הטלפון (זה מה שמאפשר להסתיר את הסמל).")
_("{n} applis discrètes", "{n} discreet apps", "{n} אפליקציות דיסקרטיות")
_("1 appli discrète", "1 discreet app", "אפליקציה דיסקרטית אחת")
_("Branchez un téléphone protégé par le Gardien pour choisir les applis discrètes.",
  "Connect a phone protected by the Guardian to choose the discreet apps.",
  "חברו טלפון שמוגן על ידי השומר כדי לבחור את האפליקציות הדיסקרטיות.")
_("Aucune appli à rendre discrète pour l'instant.", "No app to make discreet for now.",
  "אין כרגע אפליקציה להפוך לדיסקרטית.")
_("Appli discrète (icône cachée, notifications neutres)", "Discreet app (hidden icon, neutral notifications)",
  "אפליקציה דיסקרטית (סמל מוסתר, התראות נייטרליות)")
_("{name} est maintenant discrète.", "{name} is now discreet.", "{name} עכשיו דיסקרטית.")
_("{name} redevient visible normalement.", "{name} is visible normally again.", "{name} שוב גלויה כרגיל.")

TEXTS = T
