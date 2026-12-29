<?php
/**
 * send-email.php — Traitement du formulaire de contact AIRVS (airvs.fr)
 * Version 2.00 — 29/12/2026
 *
 * Reçoit les POST du formulaire de contact.html et transmet le message
 * par la fonction mail() de l'hébergement OVH mutualisé.
 *
 * Répond TOUJOURS en JSON : {"status": "ok"|"error", "message": "..."}
 * (contact.html affiche ce message tel quel côté visiteur).
 *
 * ─── CONFIGURATION À FAIRE AVANT LA MISE EN LIGNE ───
 *   1. Créer la boîte/alias « no-reply@airvs.fr » dans le manager OVH
 *      (Outils > Emails) : OVH exige un expéditeur du domaine hébergé.
 *   2. Renseigner $DESTINATAIRE ci-dessous avec l'adresse qui doit recevoir
 *      les messages (ex : contact@airvs.fr).
 * ─────────────────────────────────────────────────────
 */

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');

// ─── CONFIGURATION ─────────────────────────────────────────────────────
$DESTINATAIRE = 'contact@airvs.fr';    // ← adresse de réception des messages
$EXPEDITEUR   = 'no-reply@airvs.fr';   // ← compte/alias OVH du domaine airvs.fr
// ───────────────────────────────────────────────────────────────────────

function repondre($status, $message, $code = 200) {
    http_response_code($code);
    echo json_encode(['status' => $status, 'message' => $message], JSON_UNESCAPED_UNICODE);
    exit;
}

// Honeypot : si le champ caché « website » est rempli, c'est un robot.
// On répond un succès factice sans rien envoyer (le robot croit avoir gagné).
if (!empty($_POST['website'])) {
    repondre('ok', 'Message envoyé avec succès ! Nous vous répondrons dans les plus brefs délais.');
}

// Récupération et assainissement des champs
// (les retours chariot et chevrons sont retirés : anti-injection d'en-têtes)
function champ($nom, $max = 100) {
    $v = isset($_POST[$nom]) ? trim((string) $_POST[$nom]) : '';
    $v = str_replace(["\r", "\n", "\0", '<', '>'], '', $v);
    return mb_substr($v, 0, $max);
}

$prenom  = champ('firstName', 50);
$nom     = champ('lastName', 50);
$email   = champ('email', 100);
$sujet   = champ('subject', 20);
$message = isset($_POST['message']) ? trim((string) $_POST['message']) : '';
$message = mb_substr($message, 0, 1000);

$sujets = [
    'general'    => 'Demande générale',
    'programming'=> 'Programmation',
    'technical'  => 'Support technique',
    'partnership'=> 'Partenariat',
    'other'      => 'Autre',
];
$libelle = isset($sujets[$sujet]) ? $sujets[$sujet] : null;

// Validations côté serveur (indépendantes du JavaScript, qui peut être contourné)
if ($prenom === '' || $nom === '') {
    repondre('error', 'Merci de renseigner votre prénom et votre nom.', 400);
}
if (!filter_var($email, FILTER_VALIDATE_EMAIL)) {
    repondre('error', 'Adresse email invalide.', 400);
}
if ($libelle === null) {
    repondre('error', 'Sujet invalide.', 400);
}
if ($message === '') {
    repondre('error', 'Le message est vide.', 400);
}
if (mb_strlen($message) < 10) {
    repondre('error', 'Le message est trop court (10 caractères minimum).', 400);
}

// Corps du message
$corps = "Nouveau message depuis le formulaire de contact airvs.fr\n"
       . "-------------------------------------------------------\n"
       . "Nom     : $prenom $nom\n"
       . "Email   : $email\n"
       . "Sujet   : $libelle\n"
       . "Date    : " . date('d/m/Y H:i') . "\n"
       . "-------------------------------------------------------\n\n"
       . $message . "\n";

$entetes = "From: Formulaire AIRVS <$EXPEDITEUR>\r\n"
         . "Reply-To: $prenom $nom <$email>\r\n"
         . "MIME-Version: 1.0\r\n"
         . "Content-Type: text/plain; charset=UTF-8\r\n"
         . "X-Mailer: PHP/" . phpversion() . "\r\n";

// Encodage du sujet en UTF-8 (mail() ne gère pas l'UTF-8 brut en en-tête)
$sujet_mail = "[airvs.fr] Contact — $libelle ($prenom $nom)";
$sujet_encode = '=?UTF-8?B?' . base64_encode($sujet_mail) . '?=';

// Le 5e paramètre (-f) fixe l'adresse d'enveloppe : indispensable chez OVH
$ok = @mail($DESTINATAIRE, $sujet_encode, $corps, $entetes, '-f' . $EXPEDITEUR);

if ($ok) {
    repondre('ok', 'Message envoyé avec succès ! Nous vous répondrons dans les plus brefs délais.');
} else {
    repondre('error', "Le serveur n'a pas pu envoyer le message. Merci de réessayer plus tard.", 500);
}
