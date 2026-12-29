# Historique des versions — LiveCam F4GOP (anciennement Station Live F4GOP)

## Version 0.24.1 — plus de bandeau rouge

- Le bandeau rouge « DIRECT TERMINÉ » et son bouton « REPRENDRE LE DIRECT » sont **retirés**, avec le son qui les accompagnait. L'état de la chaîne reste affiché sous l'aperçu (« … en ligne ✓ »), et LiveCam se reconnecte toujours tout seul après une coupure Internet.

*English: the red "Stream ended" bar, its resume button and its sound are gone. The channel state is still shown under the preview, and LiveCam still reconnects by itself after an Internet cut.*

## Version 0.24.0 — retour du direct dans la fenêtre

- Case **Postes** : le bouton **Retour Twitch** montre le direct **comme les spectateurs le voient**, à la place du S-mètre. La fréquence, le mode et le S restent affichés dessous. **S-mètre** remet le cadran et arrête la vidéo.
- **⇄ Échanger** met le retour Twitch en grand à la place de la caméra, et la caméra en petit ; un clic sur la petite image de la caméra (ou le même bouton) les remet. Seule la fenêtre de LiveCam change, pas le direct.
- L'image arrive avec quelques secondes de retard, et le son est coupé au départ (il se remet avec le bouton du lecteur). La chaîne est celle de **Réglages > Twitch > Chaîne du tchat** ; cela marche aussi sur un PC qui ne diffuse pas.
- Sur un petit écran, le retour s'ouvre dans sa propre fenêtre. Sous Windows 7 et Linux, il s'ouvre dans le navigateur.

*English: the new "Twitch return" button in the radio box shows your stream as viewers see it, in place of the S-meter (a few seconds late, muted at first). "Swap" makes it large in place of the camera, without changing the stream. It opens in its own window on small screens, and in the browser on Windows 7 and Linux.*

## Version 0.23.0 — alerte quand le direct coupe

- Pendant le direct, LiveCam **demande à Twitch si la chaîne est vraiment en ligne** (« … en ligne ✓ » sous l'aperçu). Il suffit d'être connecté avec son propre compte, même quand le direct passe sur la chaîne d'un radio-club : c'est la chaîne indiquée dans **Réglages > Twitch > Chaîne du tchat**.
- Si la vidéo est coupée, un **bandeau rouge « DIRECT TERMINÉ »** s'affiche avec un son, et le bouton **REPRENDRE LE DIRECT** refait la connexion ; le bandeau part quand le direct reprend. Twitch signale une coupure avec une ou deux minutes de retard.
- Quand Internet se bloque, LiveCam restait « EN DIRECT » alors que plus rien ne partait. Il s'en aperçoit maintenant en une quinzaine de secondes et **reprend tout seul**.

*English: while streaming, LiveCam now asks Twitch whether the channel is really online (your own account is enough, even on a club's channel). If the video is cut, a red bar and a sound warn you, with a button to resume. A frozen connection is now detected in about 15 seconds and restarted automatically.*

## Version 0.22.3 — écrire dans le tchat d'une autre chaîne

- Connecter son compte pour écrire dans le tchat **ne change plus la clé de stream**. Dans la 0.22.2, elle était remplacée par celle du compte, même quand le direct passe sur la chaîne d'un radio-club. Une clé collée à la main dans Réglages > Twitch n'est plus remplacée non plus.
- Le message part dans le tchat de la chaîne indiquée dans **Réglages > Twitch > Chaîne du tchat**. LiveCam dit quand il est envoyé, et affiche en entier le motif si Twitch le refuse.

*English: signing in to write in the chat no longer replaces your stream key (0.22.2 did, even when streaming to a club's channel), nor does it replace a key pasted by hand. LiveCam now confirms when a message is sent and shows the full reason when Twitch refuses it.*

## Version 0.22.2 — écrire dans le tchat Twitch

- Onglet **Tchat Twitch** : la case **+ Twitch** envoie aussi votre message dans le **tchat Twitch**. La première fois, LiveCam affiche un code et ouvre la page de Twitch pour connecter votre compte ; LiveCam ne voit jamais le mot de passe.
- Réglages > Twitch : **Se connecter à Twitch** remplit maintenant la **clé de stream** toute seule, sans la copier.
- Après un clic sur **Afficher**, on peut taper tout de suite le message suivant. Avant, le clavier passait à la liste des durées : le deuxième message ne s'écrivait pas et la durée pouvait changer toute seule.

*English: tick "+ Twitch" to send your message to your Twitch chat as well (sign in once on Twitch's own page). Signing in also fills in the stream key by itself. After clicking Show you can type the next message right away. Before, the keyboard went to the duration list, so the second message was not typed and the duration could change by itself.*

## Version 0.22.1 — écrire son message sur la vidéo

- Dans l'onglet **Tchat Twitch**, une ligne permet d'**écrire son propre message** et de l'afficher sur la vidéo, avec son indicatif, comme un message du tchat. Ça marche aussi sans chaîne réglée.

*English: in the Twitch chat tab you can now type your own message and show it on the video with your callsign. It works without a channel set, and is not sent to Twitch.*

## Version 0.22.0 — tchat Twitch

- Le **tchat Twitch** se lit dans LiveCam, dans un onglet sous l'aperçu, à côté du journal. Il suffit de taper le nom de sa chaîne : **pas de compte ni de mot de passe**, LiveCam ne fait que lire.
- **Un clic sur un message l'affiche sur la vidéo**, pendant 10, 15, 30 ou 60 secondes, ou jusqu'à ce qu'on le retire. Il se déplace et s'agrandit à la souris.
- Un message effacé par un modérateur disparaît aussi de LiveCam **et de la vidéo**.

*English: Twitch chat. Read your channel's chat in a tab under the preview (no account or password needed) and click a message to show it on the video for a chosen time. Messages deleted by a moderator also disappear from LiveCam and from the video.*

## Version 0.21.1 — image plus fluide

- L'**aperçu** de la fenêtre principale montre maintenant **toutes les images** (30 par seconde) ; avant, il n'en montrait que 15.
- Dans le **direct** aussi, l'image de la caméra est plus fluide : des images étaient montrées deux fois et d'autres sautées.
- Si la caméra envoie moins d'images que demandé (souvent par manque de lumière), le **journal** le dit.

*English: smoother picture. The preview now shows every frame (30 per second instead of 15), and the stream no longer repeats and skips camera frames. The log tells you when the camera sends fewer frames than requested (often because of low light).*

## Version 0.21.0 — couleurs de la carte QSL

- Carte QSL : les **couleurs** se choisissent dans la fenêtre (fond du bandeau, indicatifs, locator et trait, textes). La carte change tout de suite, les couleurs sont gardées pour les suivantes, et **Couleurs d'origine** remet celles de départ.
- Le **guide PDF** livré avec le programme explique la carte QSL.

*English: the QSL card colours can now be chosen (background, callsigns, locator and line, texts), with a button to go back to the original ones.*

## Version 0.20.2 — tout visible sur un PC portable

- Sur un écran bas (PC portable en 1920 x 1080 avec Windows agrandi à 125 ou 150 %), la fenêtre principale passe toute seule en **disposition compacte** : toutes les commandes sont visibles **sans faire défiler**.
- La case **Twitch** vient sous l'aperçu, à côté du journal, chaque voie du **Son** tient sur une ligne et le vu-mètre s'adapte à la place disponible.
- Sur un écran assez haut, rien ne change.

*English: on a low screen (laptop with Windows scaled to 125 or 150 %), the main window switches to a compact layout by itself, so every control is visible without scrolling.*

## Version 0.20.1 — LSB et USB sur la carte QSL

- Carte QSL : **LSB** et **USB** ajoutés à la liste des modes. Le mode lu sur le poste est écrit tel quel (LSB ou USB) au lieu de SSB ; SSB reste dans la liste.

*English: LSB and USB added to the QSL card modes; the mode read from the radio is now written as LSB or USB instead of SSB.*

## Version 0.20.0 — ma carte QSL

- Nouveau bouton **QSL** (fenêtre principale) : LiveCam fabrique ta **carte QSL** de 14 x 9 cm, une grande photo avec un bandeau en dessous (indicatif, locator, contact, matériel, message).
- La photo est au choix l'**image de la caméra** (prise après 3 secondes, sans la météo, l'heure ni le bandeau du direct) ou une **image importée**. On la glisse pour la cadrer, la molette zoome, et **Image entière** la montre sans rien couper.
- La **date**, l'**heure UTC**, la **fréquence** et le **mode** sont lus sur le poste choisi, avec sa puissance et son antenne ; il reste à taper l'indicatif du correspondant et le RST. Tout peut être corrigé à la main.
- La carte s'enregistre en **image** (JPEG ou PNG) ou en **PDF à imprimer**.

*English: new QSL button. LiveCam makes a 14 x 9 cm QSL card from the camera image or an imported picture, filled in with UTC time, frequency and mode read from the radio, and saves it as an image or a printable PDF.*

## Version 0.19.5 — guide PDF mis à jour

- Le **guide PDF** (bouton **Guide (PDF)**), en français et en anglais, explique les nouveautés depuis la 0.16 : **bulle de texte** et sa pointe, **GIF animés** collés, **horloge UTC**, arrêt du direct sans question, **décodeur morse** (bande de texte, fenêtre sur la vidéo, clic droit pour effacer).
- Captures d'écran refaites avec les nouveaux boutons, et tableau « Souris et clavier » complété.

*English: the PDF guide now covers the text bubble, animated GIFs, the UTC clock, stopping the stream without a question and the Morse decoder, with new screenshots.*

## Version 0.19.4 — fenêtre réductible

- La **fenêtre principale** peut être réduite bien davantage, en largeur comme en hauteur. Avant, la hauteur des commandes (Scène, Caméra, Postes, Son, Twitch) et la taille de l'aperçu bloquaient la réduction.
- Quand la fenêtre est basse, la colonne des **commandes défile** (molette ou barre de défilement) ; dans ce cas la molette ne change pas le volume au passage.
- À l'ouverture, la fenêtre prend la hauteur nécessaire pour tout montrer, sans dépasser l'écran.

## Version 0.19.2 — effacer le texte morse au clic droit

- **Clic droit** sur le texte morse de l'aperçu (bande ou fenêtre du décodeur incrustée) : « **Effacer le texte décodé** » efface le texte sur la vidéo et dans la fenêtre, quand on veut. Le décodeur garde la note et la vitesse apprises.

## Version 0.19.1 — texte du décodeur morse stable sur la vidéo

- Fenêtre du décodeur incrustée sur la vidéo : le texte décodé ne « part et revient » plus. Quand la fenêtre était fermée, il n'en restait parfois que la dernière ligne, en haut, un court instant.

## Version 0.19.0 — décodeur morse (CW)

- Nouveau bouton **CW** (fenêtre principale) : LiveCam **décode le morse** reçu par un poste et écrit le texte **sur la vidéo** (aperçu et direct), dans un encadré, avec la vitesse en mots/minute. Les spectateurs lisent le QSO en direct.
- La fenêtre **Décodeur morse** s'ouvre avec le bouton (ou double-clic sur le texte, ou clic droit sur l'aperçu) : choix du **poste écouté** (Poste 1, 2, 3 ou micro, comme dans Son), **note** trouvée toute seule ou fixée à la main (300 à 1500 Hz), texte décodé en grand, boutons **Effacer** et **Copier**.
- **Tous les caractères** : lettres, chiffres, ponctuation (. , ? ' ! / ( ) : ; = + - _ " $ @), lettres accentuées (É È À Ç Ä Ö Ü Ñ, CH...) et signes de procédure (<AR> <SK> <KN> <BK> <AS> <KA> <CL> <SOS>, <HH> = erreur).
- La **vitesse** est apprise toute seule (de 5 à 50 mots/minute environ) et suit l'opérateur s'il accélère ou ralentit. Le décodeur suit le QSB, et les petits trous dans un trait (QSB rapide, AGC) ne le coupent plus en deux (M n'est plus lu W).
- **Squelch réglable** : il mesure si la note ressort du bruit autour d'elle (en dB) ; en dessous du squelch, rien ne s'écrit. Les parasites et le bruit de bande ne font plus de lettres, et le début d'un message n'est plus coupé (les lettres s'affichent ~0,5 s après).
- **Signaux faibles** : filtre plus étroit, réglable (large, moyen, étroit), et **petit spectre** de 300 à 1500 Hz : un clic sur un signal le décode, double-clic pour revenir à la note automatique.
- Bouton **Enregistrer 30 s** : garde 30 secondes du son écouté dans un fichier WAV sur le bureau, pour l'envoyer à F4GOP et améliorer le décodeur.
- La vitesse **et les espaces** sont appris sur la manipulation de l'opérateur : une manipulation « lourde » ou à la main ne coupe plus les indicatifs (« G 0GP H ») et ne colle plus les mots (« DEG4 »).
- Option **fenêtre du décodeur sur la vidéo** : la vraie fenêtre « Décodeur morse », telle qu'on la voit à l'écran (poste, note, filtre, spectre, signal, squelch, texte), est incrustée sur l'image, déplaçable et redimensionnable à la souris. **Ses commandes marchent directement sur l'aperçu** : boutons, cases, menus (poste, filtre), note, squelch (clic, glisser ou molette), clic sur le spectre ; on la déplace en la prenant par le texte, ou seulement le **spectre** au-dessus de la bande de texte. Sans CW, la vitesse n'est plus affichée (elle n'apprend plus sur le bruit). Les réglages de l'affichage sur la vidéo sont dans leur propre fenêtre (bouton « Réglages de l'affichage… ») : la fenêtre du décodeur reste petite.
- Bouton **Essai** : envoie « CQ CQ DE (votre indicatif) » en morse dans le décodeur, pour voir que tout marche sans signal sur le poste.
- Le texte s'affiche dans une **bande sur toute la largeur de l'image**, sur une ligne (« CW 23 WPM » au début). Sur l'aperçu, on **fait glisser** la bande vers le haut ou le bas, et on **tire son coin** (ou la molette) pour grossir le texte. Réglages : toute la largeur ou encadré, nombre de lignes, couleur du texte, fond, opacité, vitesse affichée ou non.
- Le son du poste est décodé même s'il est en **Muet** dans le direct.

*English: new CW button: LiveCam decodes the Morse code received by a radio and shows the text on the video; the Morse decoder window lets you pick the radio, set the pitch (or let it find it), and copy or clear the text; speed is learnt automatically; an adjustable squelch stops letters on noise; a Test button plays a CQ call into the decoder.*

## Version 0.18.1 — arrêter le direct sans question

- Le bouton **ARRÊTER LE DIRECT** arrête maintenant le direct **tout de suite**, sans demander « Oui / Non ».
- La question se pose désormais **quand on ferme LiveCam** : « Quitter LiveCam ? » (ou « Le direct est en cours. Quitter quand même ? » si le direct tourne encore). Pas de question quand LiveCam redémarre tout seul pour une mise à jour ou un changement de langue.

*English: the STOP STREAM button now stops the stream immediately without asking; the Yes/No confirmation is now shown when closing LiveCam instead.*

## Version 0.18.0 — horloge UTC sur la vidéo

- Nouveau bouton **UTC** (fenêtre principale) : une **horloge** s'affiche sur la vidéo (aperçu et direct), par exemple « 17:53 UTC », avec l'**heure locale en dessous** (« 18:53 Flers »). Pratique pour que les correspondants notent l'heure du QSO en direct.
- **Double-clic sur l'horloge** (ou clic droit → « Régler l'horloge… ») : afficher les **secondes**, la **date** (UTC), l'heure locale ou non et le **nom écrit à côté** (vide = la ville de la météo), la **police**, la **couleur des chiffres**, le **fond** (ou pas de fond) et sa couleur, l'opacité. Tout se voit tout de suite ; **Annuler** remet comme avant.
- Sur l'aperçu, on **fait glisser** l'horloge pour la placer et on **tire son coin** (ou la molette) pour l'agrandir. Les chiffres ne bougent pas quand l'heure change.
- Les boutons Météo, Image, Diapo, Bulle, UTC, Bandeau, Contour et Pause sont maintenant sur **deux lignes**, pour que leurs noms restent lisibles en entier.

*English: new UTC button: a clock on the video showing UTC time, with local time underneath; double-click it to show seconds or the date, rename the local time, and choose the font, colours and background; drag it to place it and pull its corner (or use the wheel) to resize it.*

## Version 0.17.0 — GIF animés collés, et taille à la molette

- Un **GIF animé** collé reste **animé** sur la vidéo (dans le direct aussi), en boucle et à sa vraie vitesse. Trois façons de le mettre : copier le fichier GIF dans l'explorateur puis **Ctrl+V** ; dans le navigateur, clic droit sur le GIF → « Copier l'image » puis **Ctrl+V** (LiveCam va chercher le vrai GIF sur le site) ; ou **glisser le fichier** directement sur l'aperçu.
- **Molette de la souris** sur l'image collée, le logo ou le diaporama : vers l'avant elle grandit, vers l'arrière elle rapetisse (environ 10 % par cran), sans que son milieu bouge. La taille s'affiche à côté de la souris.

*English: pasted animated GIFs now play on the video (copy the file, copy the image in a browser, or drag and drop it on the preview); the mouse wheel resizes the pasted image, logo and slideshow by about 10 % per notch around their centre.*

## Version 0.16.1 — pointe de la bulle dirigée à la souris

- La **pointe de la bulle** se dirige maintenant où l'on veut : en passant la souris sur la bulle, un **petit rond orange** apparaît au bout de la pointe ; on le **tire** vers la personne qui parle, dans n'importe quelle direction et à n'importe quelle distance. La pointe s'allonge et s'oriente toute seule.
- Pour la forme « Pensée », les petits ronds suivent le même chemin (il y en a plus quand c'est loin).
- La pointe suit la bulle quand on la déplace ou qu'on l'agrandit, et elle reste toujours dans l'image.
- **Double-clic sur le rond** : la pointe revient à sa place d'origine. Choisir un côté dans la liste « Pointe » fait la même chose.
- Le rond ne se voit que dans l'aperçu, pas dans le direct.

*English: the speech bubble's tail can now be pointed anywhere by dragging the orange dot at its tip in the preview (double-click the dot to reset it).*

## Version 0.16.0 — bulle de texte sur la vidéo

- Nouveau bouton **Bulle** (fenêtre principale, à côté de Diapo) : on écrit un texte, il s'affiche dans une **bulle de bande dessinée** sur la vidéo (aperçu et direct). Le **clic droit** sur l'aperçu propose aussi « Ajouter une bulle de texte… ».
- Le texte va à la ligne tout seul, et **Entrée** permet de choisir soi-même où couper.
- On choisit la **forme** (bulle, pensée avec petits ronds, ou cadre sans pointe), le côté de la **pointe**, la **couleur de la bulle**, la **couleur du texte et du tour**, l'opacité et le gras. Tout se voit sur la vidéo pendant qu'on tape ; **Annuler** remet comme avant.
- Sur l'aperçu, on **fait glisser** la bulle pour la placer et on **tire le petit carré orange** du coin pour l'agrandir (le texte grossit avec). **Double-clic** sur la bulle pour changer le texte, **clic droit** pour la retirer.
- La bulle, son texte et sa place sont gardés au prochain démarrage.

*English: new Bubble button: write a text and it appears in a comic speech bubble on the video; drag it to place it, pull its corner to resize it, double-click to edit it (shape, tail side, colours and opacity can be chosen).*

## Version 0.15.2 — texte plus clair dans Réglages → Postes

- La case devient « **Passer par Hamlib au lieu de la méthode directe** » : on a enlevé « (comme TxPix) », qui ne parlait pas à ceux qui n'utilisent pas TxPix.
- Même chose pour la ligne « Liste des postes : Hamlib 4.7.2 (308 postes) ».

*English: the Settings → Radios checkbox now reads "Use Hamlib instead of the direct method" (no more "like TxPix").*

## Version 0.15.1 — guide PDF mis à jour

- Le **guide PDF** (bouton **Guide (PDF)**) devient « Guide d'installation et d'utilisation » et explique toutes les nouveautés depuis la 0.8 : 3 postes, webcams retrouvées par leur nom, bandeau défilant, réactions animées, contours et guirlande de Noël, zoom de la caméra à la souris, image réduite déplaçable, puissance et antenne dans le bandeau, coller une image (Ctrl+V), couleur de l'écriture de la météo.
- Nouvelles captures d'écran, un tableau « Souris et clavier » et de nouvelles lignes dans « En cas de problème ».

*English: the PDF guide (Guide button) now covers every feature added since 0.8, with new screenshots and a mouse and keyboard summary.*

## Version 0.15.0 — couleur de l'écriture de la météo

- Réglages → **Météo et images** → **Couleur de l'écriture** : on choisit la couleur du texte de l'encadré météo (lieu, température et détails). Le bouton **D'origine** remet le blanc et le bleu clair d'avant.
- La couleur se voit tout de suite dans l'aperçu et dans le direct, et elle est gardée au prochain démarrage.

*English: Settings → Weather and images → Text colour lets you choose the colour of the weather text on the video ("Default" restores the original white and light blue).*

## Version 0.14.0 — coller une image sur la vidéo (Ctrl+V)

- On copie une image (navigateur, Paint, capture d'écran, ou un fichier image dans l'explorateur) puis **Ctrl+V** dans LiveCam : l'image arrive au milieu de la vidéo. Le **clic droit** sur l'aperçu propose aussi « Coller une image ».
- On la **fait glisser** pour la placer où l'on veut, et on **tire le petit carré orange** du coin en bas à droite pour l'agrandir ou la réduire (la molette marche aussi). Le cadre pointillé et le carré ne se voient que dans l'aperçu, pas dans le direct.
- **Clic droit** sur l'image pour la retirer. Une nouvelle image collée remplace l'ancienne. L'image et sa place sont gardées au prochain démarrage.
- Le coin à tirer marche aussi pour l'image fixe (logo) et le diaporama.

*English: paste an image with Ctrl+V onto the video, drag it to place it and pull its corner to resize it (right-click to remove); the corner handle also works for the logo and slideshow images.*

## Version 0.13.0 — puissance et antenne dans le bandeau des postes

- Le bandeau des postes affiche maintenant, juste après le nom du poste, **la puissance** (pastille orange, qui passe **au rouge en émission**) et **l'antenne** (pastille verte). Ordre : poste, puissance, antenne, fréquence, mode, S-mètre.
- **La puissance est lue sur le poste** quand il la donne : Kenwood, Elecraft, FlexRadio et Yaesu récents (commande PC), Icom et Xiegu (CI-V), Hamlib et flrig. Sinon, on tape la puissance à la main.
- Réglages → **Postes**, pour chaque poste : **Antenne** (texte libre, ex. « Dipôle 40 m »), **Puissance** (« Lue sur le poste », sinon valeur tapée) et **Puissance max du poste** (sert aux Icom et à Hamlib, qui donnent la puissance en %).
- Sans antenne ni puissance réglées, le bandeau reste exactement comme avant.

*English: the stations banner now shows the transmit power (orange, red while transmitting) and the antenna right after the radio name; power is read from the radio when possible (Kenwood/Elecraft/Flex/Yaesu PC, Icom CI-V, Hamlib, flrig), otherwise typed in Settings → Radios, where the antenna is also set.*

## Version 0.12.1 — image de la caméra réduite, placée où l'on veut

- Quand l'image de la caméra est **réduite** (molette vers l'arrière, moins de 100 %), on la **fait glisser à la souris** pour la mettre où l'on veut dans sa zone (en haut à droite, à gauche…). La molette réduit ou agrandit autour du point visé ; un double-clic la remet à 100 %, en plein cadre.
- La place est gardée pour chaque caméra et se voit dans le direct comme dans l'aperçu.

*English: a reduced camera picture (below 100 %) can now be dragged anywhere with the mouse; its place is kept per camera.*

## Version 0.12.0 — zoom de la caméra à la souris

- **Agrandir ou réduire l'image de la caméra avec la molette**, directement dans l'aperçu : molette vers l'avant = zoom (jusqu'à 400 %), vers l'arrière = image réduite (jusqu'à 50 %, sur le fond). Le zoom se fait autour du point visé par la souris et s'arrête un instant à 100 % en passant.
- Quand l'image est agrandie, **glisser à la souris** pour choisir la partie montrée ; **double-clic** pour revenir à 100 %. Le pourcentage s'affiche près de la souris.
- Marche dans toutes les dispositions (plein écran, côte à côte, écran + caméra) ; pour une caméra en incrustation, **Ctrl + molette** zoome dedans (la molette seule change toujours sa taille).
- Le zoom est gardé pour chaque caméra et se voit dans le direct comme dans l'aperçu.

*English: camera zoom with the mouse: wheel over the camera picture zooms in (up to 400 %) or out (down to 50 %) around the pointer, drag to pan when zoomed, double-click for 100 %; Ctrl + wheel for a picture-in-picture camera; kept per camera.*

## Version 0.11.0 — contours décoratifs

- **Contour autour de l'image du direct**, 8 styles : **filet simple, double filet, néon lumineux, coins de viseur** (avec point rouge « REC »), **cadre doré, coins arrondis, Morse** (votre indicatif écrit en points et traits tout autour) et **guirlande de Noël** (sapin en festons, boules de couleur qui clignotent, nœud rouge à chaque coin).
- Le contour entoure l'image au-dessus du bandeau des postes et laisse la place au bandeau défilant ; la météo, les images et les réactions passent par-dessus.
- Réglages → **Contour** : style, couleur, épaisseur, opacité, avec un aperçu immédiat.
- Bouton **Contour** dans la fenêtre principale, à côté de Météo / Image / Diapo / Bandeau / Pause : l'affiche ou le retire pendant le direct.
- Dessiné par LiveCam : même rendu sous Windows 7, 10, 11 et Linux.

*English: decorative frame around the live picture, 8 styles (single line, double line, neon, viewfinder corners, gold frame, rounded corners, Morse callsign, blinking Christmas garland); Settings → Frame and a "Frame" button in the main window.*

## Version 0.10.0 — réactions animées

- **Émoticônes animées dans le direct** : une ligne de 7 boutons dans la fenêtre principale, sous Météo / Image / Diapo / Bandeau / Pause : **sourire, rire, clin d'œil, cœur, pouce levé, étoile et « 73 »**. Un clic fait monter l'émoticône sur l'image : elle apparaît en grossissant, ondule en montant, s'anime (clin d'œil, cœur qui bat, étoile qui tourne, ondes autour du 73) et s'efface au bout de 4 secondes. Raccourcis **Ctrl+1 à Ctrl+7**.
- Visible dans l'aperçu comme dans le direct, aussi pendant l'écran de pause ; elles ne passent jamais sur le bandeau des postes ni sur le bandeau défilant.
- Réglages → **Réactions** : côté où elles montent (droite, centre, gauche), taille, nombre d'émoticônes par clic.
- Dessinées par LiveCam (aucune police d'emoji nécessaire) : même rendu sous Windows 7, 10, 11 et Linux.

*English: animated reactions: 7 buttons in the main window (smile, laugh, wink, heart, thumbs up, star, "73") send an animated emoticon up the live picture for 4 seconds; Ctrl+1 to Ctrl+7; side, size and count in Settings → Reactions.*

## Version 0.9.0 — bandeau défilant

- **Bandeau de texte défilant** dans le direct (Réglages → **Bandeau défilant**) : jusqu'à **5 messages**, chacun avec **sa couleur** et une case pour l'afficher ou non ; ils défilent de droite à gauche, séparés par ◆.
- Réglages : **en bas** (juste au-dessus du bandeau des postes) ou **en haut** de l'image, **couleur et opacité du fond**, couleur du séparateur et du filet, **taille** du texte, **vitesse** (lente, normale, rapide), gras.
- Bouton **Bandeau** dans la fenêtre principale, à côté de Météo / Image / Diapo / Pause : l'affiche ou le retire pendant le direct. Il reste visible pendant l'écran de pause.
- La météo, l'image fixe et le diaporama se placent tout seuls à côté du bandeau défilant, sans être cachés.

*English: scrolling text banner with up to 5 messages, each in its own colour; bottom or top position, background colour and opacity, size and speed; "Ticker" button in the main window.*

## Version 0.8.3 — retour à 2 caméras

- La **3e caméra est retirée** : trois webcams USB demandent plus de débit que la plupart des PC n'en donnent, et Windows refuse d'ouvrir la troisième (« impossible d'ouvrir la source »). LiveCam revient à **2 caméras** (côte à côte ou incrustation, *Inverser*).
- Le **3e poste reste** : bandeau, S-mètre, ON AIR et son « Poste 3 » sont inchangés.
- Réglages existants gardés : la Caméra 3 disparaît simplement ; les webcams restent retrouvées par leur nom (0.8.2).

*English: the third camera is removed (three USB webcams exceed the USB bandwidth of most PCs); back to 2 cameras. The third radio stays.*

## Version 0.8.2 — webcams retrouvées par leur nom

- Windows numérote les webcams (0, 1, 2…) et **change ces numéros** quand on branche une caméra de plus ou qu'on change de prise : « Caméra 2 : impossible d'ouvrir la source '1' ». LiveCam retient maintenant **le nom de chaque webcam** et la retrouve au démarrage, même si son numéro a changé : « Caméra 2 : « HD Pro Webcam C920 » retrouvée sur le numéro 2 ».
- Deux webcams identiques gardent chacune un numéro différent ; une webcam débranchée est signalée dans le journal. Les caméras IP (rtsp://…) et la mire ne sont pas concernées.
- Anciens réglages : le nom de la webcam est retenu tout seul au premier démarrage.

*English: webcams are now remembered by name and found again at startup even when Windows renumbers them (new camera plugged in, other USB port).*

## Version 0.8.1 — plusieurs webcams sur le même PC

- Chaque webcam est redemandée en **MJPG** (format compressé, bien moins gourmand en USB) après le choix de la résolution : avec certaines webcams, Windows oubliait la première demande. Le journal donne maintenant le format obtenu : « Caméra 3 : ouverte (1280x720), MJPG ».
- Une caméra qui s'ouvre mais **ne donne aucune image** pendant 5 s (souvent la prise USB saturée par plusieurs webcams) repasse **toute seule en 640x480 15 i/s**, et le journal le dit, en conseillant une autre prise USB.

*English: webcams are asked again for MJPG after the resolution is set, the log shows the format obtained, and a camera that opens without any picture (USB port overloaded) falls back to 640x480 15 fps by itself.*

## Version 0.8.0 — 3 postes et 3 caméras

- **3e poste** : Réglages → Postes, un onglet par poste (Poste 1, 2, 3), avec « Utiliser ce poste ». Bandeau du direct, S-mètre, ON AIR et son (ligne « Poste 3 ») pour chacun.
- **3e caméra** : ligne « Caméra 3 » dans la fenêtre principale, réglages des 3 caméras côte à côte. Avec 3 caméras : **1 grande + 2 petites** (la grande à gauche, deux petites l'une sur l'autre), ou **incrustation** avec deux petites caméras déplaçables à la souris (molette = taille, double-clic = place d'origine). Scène « Écran et caméras » : les 3 caméras l'une au-dessus de l'autre à droite.
- **Tourner** (anciennement *Inverser*) : la caméra suivante passe en grand.
- Réglages → Apparence : **« Bandeau du direct : seulement le poste actif »**, pour garder plus de place à l'image avec 2 ou 3 postes.
- Les réglages existants sont gardés : le 3e poste et la 3e caméra arrivent non utilisés.
- Réglages de son d'origine : « Poste 1 » et « Poste 2 » remis dans l'ordre des postes (TS-990S puis TS-890) ; ils étaient inversés.

*English: up to 3 radios and 3 cameras (1 large + 2 small, or picture-in-picture with two movable insets), "Rotate" button, option to show only the active radio in the stream banner.*

## Version 0.7.3 — TS-990S : ON AIR et lecture plus sûre

- **ON AIR avec le TS-990S** : d'après la documentation Kenwood, la réponse `IF;` du TS-990S ne contient pas l'état émission (toujours 0). LiveCam demande maintenant au poste de l'annoncer lui-même (Auto Information `AI2;`) : `TX0;` au passage en émission, `RX;` au retour. LiveCam remet `AI0;` en se fermant.
- **Kenwood qui ne répond pas à `IF;`** : LiveCam lit alors la fréquence par `FA;`, le mode par `MD;` et l'émission par `TQ;` (comme TxPix), au lieu de déclarer le poste hors ligne.
- Mode `--debug` : le journal montre aussi ce que LiveCam envoie (`-> IF;`), pas seulement les réponses du poste.

*English: ON AIR now works with the TS-990S (its IF; answer has no TX status: LiveCam uses Auto Information); Kenwood radios that refuse IF; are read with FA; / MD; / TQ;; --debug also shows what LiveCam sends.*

## Version 0.7.2 — FFmpeg fourni, liens de téléchargement directs

- **FFmpeg est fourni dans LiveCam_F4GOP_Windows.zip** (comme dans la version Windows 7/8) : plus de `winget install Gyan.FFmpeg` à taper. On décompresse, on lance, ça marche.
- S'il manque quand même (fichier effacé par un antivirus…), LiveCam propose au démarrage d'**installer FFmpeg** tout seul (winget), puis vérifie qu'il est là.
- Page GitHub et guide PDF : **« Télécharger la dernière version »** avec un lien direct pour Windows 10/11, Windows 7/8 et Linux, qui donne toujours la dernière version ; l'étape FFmpeg est retirée.

*English: FFmpeg is now included in the Windows 10/11 zip (no more winget command); if it is missing anyway, LiveCam offers to install it. Direct "download the latest version" links on the GitHub page and in the guide.*

## Version 0.7.1 — guide d'installation en PDF

- **Guide d'installation** en PDF (français et anglais), livré à côté de `LiveCam_F4GOP.exe` : téléchargement, installation sous Windows 10/11, 7/8 et Linux, FFmpeg, réglages onglet par onglet avec captures, premier direct, mises à jour, en cas de problème.
- Bouton **Guide (PDF)** à côté de *Réglages…* dans la fenêtre principale, et **Guide d'installation (PDF)** dans Réglages → Station : il ouvre le guide dans la langue de LiveCam (français, sinon anglais).
- Page GitHub : présentation en images.

*English: installation guide (PDF, English and French) shipped next to the program, opened by the new **Guide (PDF)** button; screenshots on the GitHub page.*

## Version 0.7.0 — « Se connecter à Twitch » (F4GOP)

- **Bouton « Se connecter à Twitch »** dans Réglages → Twitch : la page de la clé de stream de Twitch s'ouvre dans le navigateur (Twitch y demande l'identifiant et le mot de passe si besoin). On clique sur « Copier » à côté de la clé : **LiveCam la reçoit tout seul** et remplit la case (« Clé Twitch reçue ✓ »). Seul un texte qui a la forme d'une clé Twitch (`live_…`) est pris, et seulement pendant que la fenêtre est ouverte ; LiveCam ne voit jamais le mot de passe.
- La ligne « Compte Twitch » dit si une clé est enregistrée (« Clé de stream enregistrée ✓ ») ou si celle tapée à la main est à vérifier.
- La clé peut toujours être collée à la main, comme avant.
- Prêt pour plus tard : la connexion complète au compte (clé relue avant chaque direct) est déjà dans LiveCam ; elle s'activera quand l'application LiveCam sera déclarée chez Twitch.

*English: new "Log in to Twitch" button (Settings → Twitch): the Twitch stream-key page opens in your browser (log in there if asked), click "Copy" next to the key and LiveCam fills it in by itself.*

## Version 0.6.0 — plusieurs langues (F4GOP)

- **LiveCam parle français, anglais, allemand, espagnol et italien** : fenêtre, réglages, messages, journal, et ce qui passe dans le direct (météo, textes de l'écran pause). Par défaut, la langue du système ; à changer dans Réglages → Station → Langue (LiveCam propose de redémarrer). Les boutons standard (OK, Annuler…) suivent aussi la langue.
- Une langue = un fichier dans `stationlive/lang/` : un OM peut corriger une traduction facilement. Un essai automatique vérifie que chaque texte existe dans toutes les langues.
- Page GitHub en anglais : README.en.md.

*English: LiveCam is now available in French, English, German, Spanish and Italian (Settings → Station → Language; the system language by default).*

## Version 0.5.0 — vu-mètre au choix, caméra incrustée déplaçable, météo opaque, Windows 7 (F4GOP)

- **Choix du poste du grand vu-mètre** : clic sur la ligne d'un poste dans le cadre « Postes » pour le mettre en grand (marque « FIXÉ ») ; double-clic pour revenir en automatique (« AUTO » : le poste en émission ou manipulé). Le choix est gardé.
- **Caméra 2 incrustée déplaçable** : en mode Incrustation, glisser la petite image à la souris dans l'aperçu, molette pour la taille, double-clic pour la remettre en bas à droite. Position et taille gardées.
- **Météo opaque** : réglage « Opacité du fond » (30 à 100 %) dans Réglages → Météo et images, 100 % par défaut.
- **Version Windows 7 / 8 / 8.1 (64 bits)** : **LiveCam_F4GOP_Win7.zip**, avec Qt 5 et Python 3.8 (Qt 6 demande Windows 10), FFmpeg fourni dans le zip. Ajoutée à la page de la version quelques minutes après les autres ; la mise à jour automatique prend toujours le fichier qui correspond à votre Windows.

## Version 0.4.0 — version Linux, texte de l'écran pause (F4GOP)

- **Version Linux** : **LiveCam_F4GOP_Linux.tar.gz** pour PC 64 bits (Ubuntu 22.04 et plus, Debian 12, Linux Mint 21 et plus), fabriquée et essayée par GitHub à chaque version, avec la mise à jour automatique. Caméras V4L2 proposées par leur nom, ports `/dev/ttyUSB…` et `/dev/ttyACM…`, script `installer_raccourci.sh` pour le menu et le bureau. Voir le README pour les paquets à installer.
- **Écran pause : le texte s'affiche aussi avec un logo ou une image.** Les deux lignes (« Je reviens dans quelques minutes », « 73 et merci de votre patience ») se modifient dans Réglages → Météo et images ; une ligne vide n'est pas affichée.
- Redémarrage après mise à jour : correction d'un cas où la vérification du redémarrage s'arrêtait en route (le script était effacé pendant qu'il tournait).
- Réglages de l'écran pause simplifiés : une seule case « Logo ou image » (l'ancienne « image entière » y est reprise).

## Version 0.3.1 — écran pause de la station, redémarrage après mise à jour (F4GOP)

- **Écran Pause à l'indicatif de la station** : par défaut, il affiche l'indicatif enregistré dans Réglages → Station, en grand avec sa couleur, puis le locator et « Je reviens dans quelques minutes ». Le logo F4GOP n'est plus mis par défaut.
- **Logo de la station** au choix pour l'écran Pause (Réglages → Météo et images). Une image entière peut toujours le remplacer.
- **Tout reste visible** : l'écran Pause se place dans la place libre au-dessus du bandeau des postes et à côté de la météo, sans rien cacher.
- Image fixe dans le direct : plus d'image par défaut, chacun choisit la sienne.
- **Redémarrage automatique après une mise à jour** : une petite fenêtre montre où en est la mise à jour, LiveCam est fermé de force s'il traîne, et son redémarrage est vérifié, avec de nouveaux essais si besoin. Chaque étape est notée dans maj.log, dans le dossier des réglages.

## Version 0.3.0 — LiveCam F4GOP : nouveau nom et logo (F4GOP)

- **Nouveau nom : LiveCam F4GOP.** Le programme s'appelle maintenant LiveCam_F4GOP.exe, dans le dossier LiveCam_F4GOP, publié dans **LiveCam_F4GOP_Windows.zip**.
- **Logo** : icône de l'exe et de la fenêtre.
- **Nouvel écran Pause** : le logo en grand sur fond bleu, « Je reviens dans quelques minutes » et « 73 et merci de votre patience ».
- **Vos réglages sont repris** automatiquement depuis Station Live F4GOP (postes, caméras, son, couleurs, Twitch).
- Passage depuis la 0.2.0 : la mise à jour se fait par le bandeau comme d'habitude. Le dossier et le raccourci existants continuent de fonctionner.

## Version 0.2.0 — première version publique, mise à jour automatique (F4GOP)

- **Publication sur GitHub** et **mise à jour automatique**, avec le même système que TxPix. Au démarrage, Station Live regarde s'il existe une nouvelle version, puis la propose dans un bandeau (Nouveautés, Mettre à jour, Ignorer cette version, Plus tard). La mise à jour se télécharge, son empreinte SHA-256 est vérifiée, puis un petit script attend la fermeture de Station Live, remplace le dossier du programme et le relance. **Jamais pendant un direct** : la mise à jour attend la fin.
- Réglages → Station : case « Vérifier les mises à jour au démarrage » et bouton « Vérifier maintenant ».
- **Programme Windows comme TxPix** : le dossier StationLive_F4GOP (StationLive_F4GOP.exe et _internal) est publié dans **StationLive_F4GOP_Windows.zip**. Il démarre vite, et **Hamlib 4.7.2** (rigctld) est intégré.
- **PortAudio sans WDM-KS**, comme TxPix, pour éviter un plantage au démarrage avec certains pilotes audio (FlexRadio DAX). Un autre `portaudio.dll` laissé dans le PATH par un autre programme est ignoré.
- Autotest et essais (postes de toutes marques, mise à jour) avant chaque publication.

## Version 0.1.17 — tous les postes Hamlib, comme TxPix

- Liste des **308 postes de Hamlib 4.7.2** (71 fabricants), la même que TxPix.
- Méthode directe pour Kenwood, Elecraft, Flex, Yaesu, Icom et Xiegu. Pour tous les autres postes, **rigctld est lancé automatiquement**. Case « Passer par Hamlib » pour forcer Hamlib.

## Version 0.1.16 — CAT toutes marques

- Lecture CAT Elecraft, FlexRadio, Yaesu (récents et FT-817/857/897), Icom et Xiegu (CI-V), Hamlib et flrig.

## Version 0.1.15 — liste complète des ports COM

- Ports présents en tête (✓ avec description), puis COM1 à COM99. Bouton « Actualiser ».

## Version 0.1.14 — couleurs de l'indicatif et du locator

## Version 0.1.13 — diaporama en plein écran quand les caméras sont désactivées (avec fondu)

## Version 0.1.12 — météo et images placées à la souris dans l'aperçu (molette : taille)

## Version 0.1.11 — météo (Open-Meteo), image fixe, diaporama, écran de pause

## Version 0.1.10 — thème « Système » fidèle aux couleurs de Windows

## Version 0.1.9 — deux caméras en même temps (côte à côte, incrustation, inverser)

## Version 0.1.8 — boutons des caméras, réglages par défaut de la station F4GOP

## Version 0.1.7 — textes toujours lisibles quel que soit le fond

## Version 0.1.6 — onglet Apparence (thèmes, néon style TxPix, couleur de la fréquence)

## Version 0.1.5 — vumètre multi-échelles style Kenwood (S, PO, SWR, COMP, ALC)

## Version 0.1.4 — vumètre à aiguille dans la case Postes

## Version 0.1.3 — redémarrage propre après les réglages, journal de plantage crash.log

## Version 0.1.2 — compatible FFmpeg 9, essai à blanc avant chaque direct

## Version 0.1.1 — FFmpeg trouvé automatiquement (winget)

## Version 0.1.0 — première version : diffusion vers Twitch sans OBS
