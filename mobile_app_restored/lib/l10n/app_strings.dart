import 'package:material_ui/material_ui.dart';

const Map<String, Map<String, String>> _translations =
    <String, Map<String, String>>{
  'en': <String, String>{
    'Language': 'Language',
    'Change language': 'Change language',
    'Badji Mokhtar University of Annaba': 'Badji Mokhtar University of Annaba',
    'Home': 'Home',
    'Notifications': 'Notifications',
    'Account': 'Account',
    'Student': 'Student',
    'Professor': 'Professor',
    'Login portals': 'Sign in',
    'Choose a portal, then enter your account details':
        'Choose a portal, then enter your account details',
    'Student portal': 'Student portal',
    'Professor portal': 'Professor portal',
    'Registration number (Matricule)': 'Registration number (Matricule)',
    'Enter your registration number.': 'Enter your registration number.',
    'Password': 'Password',
    'Show': 'Show',
    'Hide': 'Hide',
    'Enter your password.': 'Enter your password.',
    'Server URL (IP:Port)': 'Server URL (IP:Port)',
    'Emulator: http://10.0.2.2:8000 — phone: computer IP address':
        'Emulator: http://10.0.2.2:8000 — phone: computer IP address',
    'Invalid URL (example: http://192.168.1.20:8000).':
        'Invalid URL (example: http://192.168.1.20:8000).',
    'Sign in — student portal': 'Sign in — student portal',
    'Sign in — professor portal': 'Sign in — professor portal',
    'The account role is checked against the selected portal (A1 student / A2 professor) when connecting to the server.':
        'The account role is checked against the selected portal (A1 student / A2 professor) when connecting to the server.',
    'Unable to sign in: {error}': 'Unable to sign in: {error}',
    'Attendance QR scanner': 'Attendance QR scanner',
    'Scan Present with your camera': 'Scan Present with your camera',
    'Timetable': 'Timetable',
    'Course grades': 'Course grades',
    'TD • TP • exam • average': 'TD • TP • exam • average',
    'Absence counter': 'Absence counter',
    'Justified and unjustified': 'Justified and unjustified',
    'Exam schedule': 'Exam schedule',
    'Dates and rooms for EMD': 'Dates and rooms for EMD',
    'Resources': 'Resources',
    'Course files and links': 'Course files and links',
    'Notes': 'Notes',
    'Attendance is recorded by scanning the QR code shown by the professor. You can download resources for your enrolled courses. Grades and exam schedules appear after the administration publishes them.':
        'Attendance is recorded by scanning the QR code shown by the professor. You can download resources for your enrolled courses. Grades and exam schedules appear after the administration publishes them.',
    'View all notifications': 'View all notifications',
    'QR attendance scanner': 'QR attendance scanner',
    'Camera is off': 'Camera is off',
    'Point the camera at the QR code displayed by the professor.':
        'Point the camera at the QR code displayed by the professor.',
    'Attendance recorded': 'Attendance recorded',
    'Class': 'Class',
    'Group: {value}': 'Group: {value}',
    'Attendees: {value}': 'Attendees: {value}',
    'Scan again': 'Scan again',
    'Enter code manually': 'Enter code manually',
    'QR code': 'QR code',
    'Example: 12.3456.abcdef': 'Example: 12.3456.abcdef',
    'Record attendance with code': 'Record attendance with code',
    'No grades available': 'No grades available',
    'Grades will appear here after they are published by the administration.':
        'Grades will appear here after they are published by the administration.',
    'Grades table (out of 20)': 'Grades table (out of 20)',
    'Read only': 'Read only',
    'Course': 'Course',
    'Average': 'Average',
    'Grades are managed by the administration and cannot be changed in the app.':
        'Grades are managed by the administration and cannot be changed in the app.',
    'No absences': 'No absences',
    'Absences will appear here after they are recorded by the professor.':
        'Absences will appear here after they are recorded by the professor.',
    'Excluded': 'Excluded',
    'At risk of exclusion': 'At risk of exclusion',
    'Justified: {value}': 'Justified: {value}',
    'Unjustified: {value}': 'Unjustified: {value}',
    'Under review: {value}': 'Under review: {value}',
    'Sessions: {value}': 'Sessions: {value}',
    'At risk of exclusion: {count}/{threshold} absences':
        'At risk of exclusion: {count}/{threshold} absences',
    'Exclusion threshold: {value} unjustified absences.':
        'Exclusion threshold: {value} unjustified absences.',
    'No scheduled exams': 'No scheduled exams',
    'EMD dates will appear here once they are scheduled.':
        'EMD dates will appear here once they are scheduled.',
    'Unable to open this file on the device.':
        'Unable to open this file on the device.',
    'No resources available': 'No resources available',
    'Course files and links will appear here.':
        'Course files and links will appear here.',
    'Open file': 'Open file',
    'No classes this week': 'No classes this week',
    'Use the arrows to view another week.':
        'Use the arrows to view another week.',
    'Previous week': 'Previous week',
    'Next week': 'Next week',
    'Showing cached data — unable to refresh the timetable.':
        'Showing cached data — unable to refresh the timetable.',
    'No notifications': 'No notifications',
    'Timetable, absence, and group announcements will appear here.':
        'Timetable, absence, and group announcements will appear here.',
    'All notifications are read': 'All notifications are read',
    '{value} unread': '{value} unread',
    'Mark all as read': 'Mark all as read',
    'Sending…': 'Sending…',
    'Expired: {module}': 'Expired: {module}',
    'Urgent alert: {module} — {group}': 'Urgent alert: {module} — {group}',
    'Attendance QR and group register': 'Attendance QR and group register',
    'Unable to open the attendance register':
        'Unable to open the attendance register',
    'Please try again.': 'Please try again.',
    'Group taught': 'Group taught',
    'Entire cohort': 'Entire cohort',
    'Group {value}': 'Group {value}',
    'Attendance QR code': 'Attendance QR code',
    'Refreshes every {value} sec': 'Refreshes every {value} sec',
    'Closed': 'Closed',
    'Unable to refresh code: {error}': 'Unable to refresh code: {error}',
    'Attendance window has ended.': 'Attendance window has ended.',
    'Generating code…': 'Generating code…',
    'Refreshes in {value} seconds': 'Refreshes in {value} seconds',
    'Attendance register — {value}': 'Attendance register — {value}',
    'Present': 'Present',
    'Absent': 'Absent',
    'Pending': 'Pending',
    'No students in this group.': 'No students in this group.',
    'Students at risk of exclusion: {count} of {total}.':
        'Students at risk of exclusion: {count} of {total}.',
    'At risk of exclusion: {value}/3 absences':
        'At risk of exclusion: {value}/3 absences',
    'Toggle attendance': 'Toggle attendance',
    'Current / next class — when': 'Current / next class — when',
    'Next class — when': 'Next class — when',
    'Late': 'Late',
    'Remaining {value}': 'Remaining {value}',
    'Where: {value}': 'Where: {value}',
    'Who: {value}': 'Who: {value}',
    'The attendance register has not been opened for this class yet.':
        'The attendance register has not been opened for this class yet.',
    'The QR code will be available on the day of the class.':
        'The QR code will be available on the day of the class.',
    'You have not opened the attendance register after 15 minutes — you have 5 extra minutes.':
        'You have not opened the attendance register after 15 minutes — you have 5 extra minutes.',
    'No upcoming classes are scheduled.': 'No upcoming classes are scheduled.',
    'Group risk indicator': 'Group risk indicator',
    'Rooms, times, and groups': 'Rooms, times, and groups',
    'Urgent group announcement': 'Urgent group announcement',
    'Instant notification to a section/group':
        'Instant notification to a section/group',
    'Make-up class / room change request':
        'Make-up class / room change request',
    'Report an absence': 'Report an absence',
    'Absence lists': 'Absence lists',
    'Attendance register archive': 'Attendance register archive',
    'Open Notifications to follow the countdown (5 extra minutes) before absences are recorded automatically.':
        'Open Notifications to follow the countdown (5 extra minutes) before absences are recorded automatically.',
    'No classes': 'No classes',
    'Your classes will appear here after the timetable is published.':
        'Your classes will appear here after the timetable is published.',
    'When: {value}': 'When: {value}',
    'Announcement sent to {value} students.':
        'Announcement sent to {value} students.',
    'An instant notification is sent to students in the selected specialty, section, and group.':
        'An instant notification is sent to students in the selected specialty, section, and group.',
    'Specialty code': 'Specialty code',
    'Enter the specialty code.': 'Enter the specialty code.',
    'Section': 'Section',
    'Enter the section.': 'Enter the section.',
    'Group': 'Group',
    'Group 1 (leave blank for the whole cohort)':
        'Group 1 (leave blank for the whole cohort)',
    'Announcement title': 'Announcement title',
    'Urgent announcement': 'Urgent announcement',
    'Announcement text': 'Announcement text',
    'Bring your laptop to the TP class…': 'Bring your laptop to the TP class…',
    'Enter the announcement text.': 'Enter the announcement text.',
    'Send announcement': 'Send announcement',
    'No cancelled class is available for a make-up request.':
        'No cancelled class is available for a make-up request.',
    'No published class is available for a room change.':
        'No published class is available for a room change.',
    'Change the room, date, or time before sending the request.':
        'Change the room, date, or time before sending the request.',
    'Request sent to the department head.':
        'Request sent to the department head.',
    'Make-up class / room change': 'Make-up class / room change',
    'Make-up or room-change requests are reviewed before the timetable is updated.':
        'Make-up or room-change requests are reviewed before the timetable is updated.',
    'Make-up class (Rattrapage)': 'Make-up class (Rattrapage)',
    'Room change (Changement de salle)': 'Room change (Changement de salle)',
    'Request type': 'Request type',
    'Related class': 'Related class',
    'Proposed date: {value}': 'Proposed date: {value}',
    'From (HH:MM)': 'From (HH:MM)',
    'Enter a valid time.': 'Enter a valid time.',
    'To (HH:MM)': 'To (HH:MM)',
    'Must be after the start time.': 'Must be after the start time.',
    'Room': 'Room',
    'Enter the room.': 'Enter the room.',
    'Reason': 'Reason',
    'Enter the reason for the request.': 'Enter the reason for the request.',
    'Send request': 'Send request',
    'Absence report': 'Absence report',
    'When a published class is selected, its students and the administration are notified.':
        'When a published class is selected, its students and the administration are notified.',
    'Absence date: {value}': 'Absence date: {value}',
    'No published class on this date; only the department will be notified.':
        'No published class on this date; only the department will be notified.',
    'Absence reason': 'Absence reason',
    'Enter the reason for the absence.': 'Enter the reason for the absence.',
    'Notify administration and students': 'Notify administration and students',
    'No registers': 'No registers',
    'Attendance registers you opened will appear here.':
        'Attendance registers you opened will appear here.',
    'Student card': 'Student card',
    'Full name': 'Full name',
    'Registration number': 'Registration number',
    'Specialty': 'Specialty',
    'Level': 'Level',
    'Academic year': 'Academic year',
    'Professor card': 'Professor card',
    'Refresh professor details': 'Refresh professor details',
    'Assigned courses': 'Assigned courses',
    'Loading assigned courses…': 'Loading assigned courses…',
    'No assigned courses.': 'No assigned courses.',
    'Unable to load course details: {error}':
        'Unable to load course details: {error}',
    'Cancel': 'Cancel',
    'Edit': 'Edit',
    'Invalid server address (example: http://192.168.1.20:8000).':
        'Invalid server address (example: http://192.168.1.20:8000).',
    'Server address saved.': 'Server address saved.',
    'Log out': 'Log out',
    'Do you want to log out of the app?': 'Do you want to log out of the app?',
    'Exit': 'Exit',
    'Server address': 'Server address',
    'Saving…': 'Saving…',
    'Save address': 'Save address',
    'Invalid file response.': 'Invalid file response.',
    'The server is not responding. Check the server address in settings.':
        'The server is not responding. Check the server address in settings.',
    'The server took too long to prepare a response.':
        'The server took too long to prepare a response.',
    'Could not connect to the server. Check the server address and Wi-Fi network.':
        'Could not connect to the server. Check the server address and Wi-Fi network.',
    'The server rejected the secure connection (invalid certificate).':
        'The server rejected the secure connection (invalid certificate).',
    'The request was cancelled.': 'The request was cancelled.',
    'Invalid response from the server.': 'Invalid response from the server.',
    'Session expired. Please sign in again.':
        'Session expired. Please sign in again.',
    'Your role does not allow this action.':
        'Your role does not allow this action.',
    'The operation conflicts with the current state.':
        'The operation conflicts with the current state.',
    'Invalid sign-in response.': 'Invalid sign-in response.',
    'Account role is not specified.': 'Account role is not specified.',
    'This account does not belong to the selected portal.':
        'This account does not belong to the selected portal.',
    'Failed to load data. Check your network and server.':
        'Failed to load data. Check your network and server.',
    'Try again': 'Try again',
    'Day': 'Day',
    'Week': 'Week',
    'Today': 'Today',
    'Could not save language preference: {error}':
        'Could not save language preference: {error}',
    'Language saved, but notification settings could not be updated: {error}':
        'Language saved, but notification settings could not be updated: {error}',
    'Group taught • group risk indicator':
        'Group taught • group risk indicator',
    'Advance absence declaration': 'Advance absence declaration',
    'Absence alert': 'Absence alert',
    'Absence report sent: {admins} administrators and {students} students.':
        'Absence report sent: {admins} administrators and {students} students.',
    'Present {value}': 'Present {value}',
    'Absent {value}': 'Absent {value}',
    'PROGRES — Student card': 'PROGRES — Student card',
    'Version 1.0.0 — R2 Pédagogie': 'Version 1.0.0 — R2 Pédagogie',
    'Could not connect to server: {error}':
        'Could not connect to server: {error}',
    'Server error {value}': 'Server error {value}',
    'Light mode': 'Light mode',
    'Dark mode': 'Dark mode',
    'Language settings': 'Language settings',
  },
  'fr': <String, String>{
    'Language': 'Langue',
    'Change language': 'Changer de langue',
    'Badji Mokhtar University of Annaba': 'Université Badji Mokhtar d’Annaba',
    'Light mode': 'Mode clair',
    'Dark mode': 'Mode sombre',
    'Language settings': 'Langue',
    'Home': 'Accueil',
    'Notifications': 'Notifications',
    'Account': 'Compte',
    'Student': 'Étudiant',
    'Professor': 'Enseignant',
    'Login portals': 'Connexion',
    'Choose a portal, then enter your account details':
        'Choisissez un espace, puis saisissez vos identifiants',
    'Student portal': 'Espace étudiant',
    'Professor portal': 'Espace enseignant',
    'Registration number (Matricule)': 'Matricule',
    'Enter your registration number.': 'Saisissez votre matricule.',
    'Password': 'Mot de passe',
    'Show': 'Afficher',
    'Hide': 'Masquer',
    'Enter your password.': 'Saisissez votre mot de passe.',
    'Server URL (IP:Port)': 'Adresse du serveur (IP:Port)',
    'Emulator: http://10.0.2.2:8000 — phone: computer IP address':
        'Émulateur : http://10.0.2.2:8000 — téléphone : adresse IP de l’ordinateur',
    'Invalid URL (example: http://192.168.1.20:8000).':
        'Adresse invalide (exemple : http://192.168.1.20:8000).',
    'Sign in — student portal': 'Connexion — espace étudiant',
    'Sign in — professor portal': 'Connexion — espace enseignant',
    'The account role is checked against the selected portal (A1 student / A2 professor) when connecting to the server.':
        'Le rôle du compte est vérifié selon l’espace choisi (A1 étudiant / A2 enseignant) lors de la connexion au serveur.',
    'Unable to sign in: {error}': 'Connexion impossible : {error}',
    'Attendance QR scanner': 'Scanner QR de présence',
    'Scan Present with your camera': 'Enregistrer la présence avec la caméra',
    'Timetable': 'Emploi du temps',
    'Course grades': 'Notes des matières',
    'TD • TP • exam • average': 'TD • TP • examen • moyenne',
    'Absence counter': 'Compteur d’absences',
    'Justified and unjustified': 'Justifiées et non justifiées',
    'Exam schedule': 'Planning des examens',
    'Dates and rooms for EMD': 'Dates et salles des EMD',
    'Resources': 'Ressources',
    'Course files and links': 'Fichiers et liens des matières',
    'Notes': 'Informations',
    'Attendance is recorded by scanning the QR code shown by the professor. You can download resources for your enrolled courses. Grades and exam schedules appear after the administration publishes them.':
        'La présence est enregistrée en scannant le QR code affiché par l’enseignant. Vous pouvez télécharger les ressources de vos matières. Les notes et les examens apparaissent après leur publication par l’administration.',
    'View all notifications': 'Voir toutes les notifications',
    'QR attendance scanner': 'Scanner QR de présence',
    'Camera is off': 'Caméra désactivée',
    'Point the camera at the QR code displayed by the professor.':
        'Dirigez la caméra vers le QR code affiché par l’enseignant.',
    'Attendance recorded': 'Présence enregistrée',
    'Class': 'Cours',
    'Group: {value}': 'Groupe : {value}',
    'Attendees: {value}': 'Présents : {value}',
    'Scan again': 'Scanner à nouveau',
    'Enter code manually': 'Saisir le code manuellement',
    'QR code': 'QR code',
    'Example: 12.3456.abcdef': 'Exemple : 12.3456.abcdef',
    'Record attendance with code': 'Enregistrer la présence avec le code',
    'No grades available': 'Aucune note disponible',
    'Grades will appear here after they are published by the administration.':
        'Les notes apparaîtront ici après leur publication par l’administration.',
    'Grades table (out of 20)': 'Tableau des notes (sur 20)',
    'Read only': 'Lecture seule',
    'Course': 'Matière',
    'Average': 'Moyenne',
    'Grades are managed by the administration and cannot be changed in the app.':
        'Les notes sont gérées par l’administration et ne peuvent pas être modifiées dans l’application.',
    'No absences': 'Aucune absence',
    'Absences will appear here after they are recorded by the professor.':
        'Les absences apparaîtront ici après leur saisie par l’enseignant.',
    'Excluded': 'Exclu',
    'At risk of exclusion': 'Risque d’exclusion',
    'Justified: {value}': 'Justifiées : {value}',
    'Unjustified: {value}': 'Non justifiées : {value}',
    'Under review: {value}': 'En attente : {value}',
    'Sessions: {value}': 'Séances : {value}',
    'At risk of exclusion: {count}/{threshold} absences':
        'Risque d’exclusion : {count}/{threshold} absences',
    'Exclusion threshold: {value} unjustified absences.':
        'Seuil d’exclusion : {value} absences non justifiées.',
    'No scheduled exams': 'Aucun examen programmé',
    'EMD dates will appear here once they are scheduled.':
        'Les dates des EMD apparaîtront ici dès leur programmation.',
    'Unable to open this file on the device.':
        'Impossible d’ouvrir ce fichier sur l’appareil.',
    'No resources available': 'Aucune ressource disponible',
    'Course files and links will appear here.':
        'Les fichiers et liens des matières apparaîtront ici.',
    'Open file': 'Ouvrir le fichier',
    'No classes this week': 'Aucun cours cette semaine',
    'Use the arrows to view another week.':
        'Utilisez les flèches pour afficher une autre semaine.',
    'Previous week': 'Semaine précédente',
    'Next week': 'Semaine suivante',
    'Showing cached data — unable to refresh the timetable.':
        'Données en cache affichées — impossible d’actualiser l’emploi du temps.',
    'No notifications': 'Aucune notification',
    'Timetable, absence, and group announcements will appear here.':
        'Les alertes de l’emploi du temps, des absences et du groupe apparaîtront ici.',
    'All notifications are read': 'Toutes les notifications sont lues',
    '{value} unread': '{value} non lues',
    'Mark all as read': 'Tout marquer comme lu',
    'Sending…': 'Envoi…',
    'Expired: {module}': 'Expiré : {module}',
    'Urgent alert: {module} — {group}': 'Alerte urgente : {module} — {group}',
    'Attendance QR and group register': 'QR de présence et registre du groupe',
    'Unable to open the attendance register':
        'Impossible d’ouvrir le registre de présence',
    'Please try again.': 'Veuillez réessayer.',
    'Group taught': 'Groupe enseigné',
    'Entire cohort': 'Toute la promotion',
    'Group {value}': 'Groupe {value}',
    'Attendance QR code': 'QR de présence',
    'Refreshes every {value} sec': 'Renouvelé toutes les {value} s',
    'Closed': 'Fermé',
    'Unable to refresh code: {error}':
        'Impossible d’actualiser le code : {error}',
    'Attendance window has ended.': 'La période de présence est terminée.',
    'Generating code…': 'Génération du code…',
    'Refreshes in {value} seconds': 'Renouvellement dans {value} secondes',
    'Attendance register — {value}': 'Registre de présence — {value}',
    'Present': 'Présent',
    'Absent': 'Absent',
    'Pending': 'En attente',
    'No students in this group.': 'Aucun étudiant dans ce groupe.',
    'Students at risk of exclusion: {count} of {total}.':
        'Étudiants à risque d’exclusion : {count} sur {total}.',
    'At risk of exclusion: {value}/3 absences':
        'Risque d’exclusion : {value}/3 absences',
    'Toggle attendance': 'Modifier la présence',
    'Current / next class — when': 'Cours en cours / suivant — horaire',
    'Next class — when': 'Prochain cours — horaire',
    'Late': 'En retard',
    'Remaining {value}': 'Restant : {value}',
    'Where: {value}': 'Lieu : {value}',
    'Who: {value}': 'Groupe : {value}',
    'The attendance register has not been opened for this class yet.':
        'Le registre de présence n’a pas encore été ouvert pour ce cours.',
    'The QR code will be available on the day of the class.':
        'Le QR code sera disponible le jour du cours.',
    'You have not opened the attendance register after 15 minutes — you have 5 extra minutes.':
        'Vous n’avez pas ouvert le registre après 15 minutes — vous disposez de 5 minutes supplémentaires.',
    'No upcoming classes are scheduled.':
        'Aucun cours à venir n’est programmé.',
    'Group risk indicator': 'Indicateur de risque du groupe',
    'Rooms, times, and groups': 'Salles, horaires et groupes',
    'Urgent group announcement': 'Annonce urgente au groupe',
    'Instant notification to a section/group':
        'Notification immédiate à une section/un groupe',
    'Make-up class / room change request':
        'Demande de rattrapage / changement de salle',
    'Report an absence': 'Signaler une absence',
    'Absence lists': 'Listes des absences',
    'Attendance register archive': 'Archives des registres de présence',
    'Open Notifications to follow the countdown (5 extra minutes) before absences are recorded automatically.':
        'Ouvrez Notifications pour suivre le compte à rebours (5 minutes supplémentaires) avant l’enregistrement automatique des absences.',
    'No classes': 'Aucun cours',
    'Your classes will appear here after the timetable is published.':
        'Vos cours apparaîtront ici après la publication de l’emploi du temps.',
    'When: {value}': 'Horaire : {value}',
    'Announcement sent to {value} students.':
        'Annonce envoyée à {value} étudiants.',
    'An instant notification is sent to students in the selected specialty, section, and group.':
        'Une notification immédiate est envoyée aux étudiants de la spécialité, section et groupe sélectionnés.',
    'Specialty code': 'Code de spécialité',
    'Enter the specialty code.': 'Saisissez le code de spécialité.',
    'Section': 'Section',
    'Enter the section.': 'Saisissez la section.',
    'Group': 'Groupe',
    'Group 1 (leave blank for the whole cohort)':
        'Groupe 1 (laisser vide pour toute la promotion)',
    'Announcement title': 'Titre de l’annonce',
    'Urgent announcement': 'Annonce urgente',
    'Announcement text': 'Texte de l’annonce',
    'Bring your laptop to the TP class…': 'Apportez votre ordinateur au TP…',
    'Enter the announcement text.': 'Saisissez le texte de l’annonce.',
    'Send announcement': 'Envoyer l’annonce',
    'No cancelled class is available for a make-up request.':
        'Aucun cours annulé disponible pour une demande de rattrapage.',
    'No published class is available for a room change.':
        'Aucun cours publié disponible pour un changement de salle.',
    'Change the room, date, or time before sending the request.':
        'Modifiez la salle, la date ou l’horaire avant d’envoyer la demande.',
    'Request sent to the department head.':
        'Demande envoyée au chef de département.',
    'Make-up class / room change': 'Rattrapage / changement de salle',
    'Make-up or room-change requests are reviewed before the timetable is updated.':
        'Les demandes de rattrapage ou de changement de salle sont examinées avant la mise à jour de l’emploi du temps.',
    'Make-up class (Rattrapage)': 'Cours de rattrapage',
    'Room change (Changement de salle)': 'Changement de salle',
    'Request type': 'Type de demande',
    'Related class': 'Cours concerné',
    'Proposed date: {value}': 'Date proposée : {value}',
    'From (HH:MM)': 'De (HH:MM)',
    'Enter a valid time.': 'Saisissez une heure valide.',
    'To (HH:MM)': 'À (HH:MM)',
    'Must be after the start time.': 'Doit être après l’heure de début.',
    'Room': 'Salle',
    'Enter the room.': 'Saisissez la salle.',
    'Reason': 'Motif',
    'Enter the reason for the request.': 'Saisissez le motif de la demande.',
    'Send request': 'Envoyer la demande',
    'Absence report': 'Déclaration d’absence',
    'When a published class is selected, its students and the administration are notified.':
        'Si un cours publié est sélectionné, ses étudiants et l’administration sont avertis.',
    'Absence date: {value}': 'Date d’absence : {value}',
    'No published class on this date; only the department will be notified.':
        'Aucun cours publié à cette date ; seul le département sera averti.',
    'Absence reason': 'Motif de l’absence',
    'Enter the reason for the absence.': 'Saisissez le motif de l’absence.',
    'Notify administration and students':
        'Avertir l’administration et les étudiants',
    'No registers': 'Aucun registre',
    'Attendance registers you opened will appear here.':
        'Les registres de présence que vous avez ouverts apparaîtront ici.',
    'Student card': 'Carte étudiant',
    'Full name': 'Nom complet',
    'Registration number': 'Matricule',
    'Specialty': 'Spécialité',
    'Level': 'Niveau',
    'Academic year': 'Année universitaire',
    'Professor card': 'Carte enseignant',
    'Refresh professor details': 'Actualiser les informations de l’enseignant',
    'Assigned courses': 'Matières attribuées',
    'Loading assigned courses…': 'Chargement des matières attribuées…',
    'No assigned courses.': 'Aucune matière attribuée.',
    'Unable to load course details: {error}':
        'Impossible de charger les informations des matières : {error}',
    'Cancel': 'Annuler',
    'Edit': 'Modifier',
    'Invalid server address (example: http://192.168.1.20:8000).':
        'Adresse du serveur invalide (exemple : http://192.168.1.20:8000).',
    'Server address saved.': 'Adresse du serveur enregistrée.',
    'Log out': 'Déconnexion',
    'Do you want to log out of the app?':
        'Voulez-vous vous déconnecter de l’application ?',
    'Exit': 'Quitter',
    'Server address': 'Adresse du serveur',
    'Saving…': 'Enregistrement…',
    'Save address': 'Enregistrer l’adresse',
    'Invalid file response.': 'Réponse de fichier invalide.',
    'The server is not responding. Check the server address in settings.':
        'Le serveur ne répond pas. Vérifiez son adresse dans les paramètres.',
    'The server took too long to prepare a response.':
        'Le serveur a mis trop de temps à préparer une réponse.',
    'Could not connect to the server. Check the server address and Wi-Fi network.':
        'Connexion au serveur impossible. Vérifiez son adresse et le réseau Wi-Fi.',
    'The server rejected the secure connection (invalid certificate).':
        'Le serveur a refusé la connexion sécurisée (certificat invalide).',
    'The request was cancelled.': 'La requête a été annulée.',
    'Invalid response from the server.': 'Réponse invalide du serveur.',
    'Session expired. Please sign in again.':
        'Session expirée. Veuillez vous reconnecter.',
    'Your role does not allow this action.':
        'Votre rôle ne permet pas cette action.',
    'The operation conflicts with the current state.':
        'L’opération est incompatible avec l’état actuel.',
    'Invalid sign-in response.': 'Réponse de connexion invalide.',
    'Account role is not specified.': 'Le rôle du compte n’est pas défini.',
    'This account does not belong to the selected portal.':
        'Ce compte ne correspond pas à l’espace sélectionné.',
    'Failed to load data. Check your network and server.':
        'Impossible de charger les données. Vérifiez votre réseau et le serveur.',
    'Try again': 'Réessayer',
    'Day': 'Day',
    'Week': 'Semaine',
    'Today': 'Aujourd’hui',
    'Could not save language preference: {error}':
        'Impossible d’enregistrer la préférence de langue : {error}',
    'Language saved, but notification settings could not be updated: {error}':
        'Langue enregistrée, mais impossible de mettre à jour les paramètres de notification : {error}',
    'Group taught • group risk indicator':
        'Groupe enseigné • indicateur de risque',
    'Advance absence declaration': 'Déclaration préalable d’absence',
    'Absence alert': 'Alerte d’absence',
    'Absence report sent: {admins} administrators and {students} students.':
        'Absence signalée : {admins} membres de l’administration et {students} étudiants.',
    'Present {value}': 'Présents : {value}',
    'Absent {value}': 'Absents : {value}',
    'PROGRES — Student card': 'PROGRES — Carte étudiant',
    'Version 1.0.0 — R2 Pédagogie': 'Version 1.0.0 — R2 Pédagogie',
    'Could not connect to server: {error}':
        'Connexion au serveur impossible : {error}',
    'Server error {value}': 'Erreur serveur {value}',
  },
};

String tr(
  BuildContext context,
  String english,
  String arabic, [
  Map<String, Object?> arguments = const <String, Object?>{},
]) {
  final language = Localizations.localeOf(context).languageCode;
  final template =
      language == 'ar' ? arabic : _translations[language]?[english] ?? english;
  return arguments.entries.fold(
    template,
    (value, entry) =>
        value.replaceAll('{${entry.key}}', entry.value?.toString() ?? ''),
  );
}

String localizedGroupLabel(BuildContext context, String label) {
  if (label == 'الدفعة كاملة') {
    return tr(context, 'Entire cohort', label);
  }
  const arabicGroupPrefix = 'فوج ';
  if (label.startsWith(arabicGroupPrefix)) {
    return tr(
      context,
      'Group {value}',
      'فوج {value}',
      <String, Object?>{'value': label.substring(arabicGroupPrefix.length)},
    );
  }
  return label;
}
