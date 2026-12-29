<?php
// Protection contre les injections
function cleanInput($data) {
    $data = trim($data);
    $data = stripslashes($data);
    $data = htmlspecialchars($data);
    return $data;
}

// Vérification que le formulaire a été soumis
if ($_SERVER["REQUEST_METHOD"] == "POST") {
    // Récupération et nettoyage des données
    $firstName = cleanInput($_POST['firstName']);
    $lastName = cleanInput($_POST['lastName']);
    $email = cleanInput($_POST['email']);
    $subject = cleanInput($_POST['subject']);
    $message = cleanInput($_POST['message']);

    // Adresse email de destination
    $to = "contact@airvs.fr";

    // Création du sujet complet
    $emailSubject = "Contact AIRVS Radio - " . $subject;

    // Création du corps du message
    $emailBody = "Nouveau message de contact :\n\n";
    $emailBody .= "Nom : " . $lastName . "\n";
    $emailBody .= "Prénom : " . $firstName . "\n";
    $emailBody .= "Email : " . $email . "\n";
    $emailBody .= "Sujet : " . $subject . "\n\n";
    $emailBody .= "Message :\n" . $message . "\n";

    // En-têtes de l'email
    $headers = "From: " . $email . "\r\n";
    $headers .= "Reply-To: " . $email . "\r\n";
    $headers .= "X-Mailer: PHP/" . phpversion();

    // Envoi de l'email
    if(mail($to, $emailSubject, $emailBody, $headers)) {
        // Redirection avec un message de succès
        header("Location: contact.html?status=success");
        exit();
    } else {
        // Redirection avec un message d'erreur
        header("Location: contact.html?status=error");
        exit();
    }
}
?>