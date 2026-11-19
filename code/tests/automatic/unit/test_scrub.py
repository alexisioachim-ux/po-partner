# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The scrub: emails, phones, the authors' names and companies replaced; ordinary words left alone."""

from backend.domain.scrub import Identity, Scrubber

FREE_MAIL_DOMAINS = {"gmail.com", "orange.fr"}


def scrub(text: str, *identities: Identity) -> tuple[str, int]:
    return Scrubber(identities, FREE_MAIL_DOMAINS).scrub(text)


def test_emails_and_phone_numbers_are_replaced_without_any_identity():
    text = "Écrivez à lea.martin+pro@acme-studio.fr, au 06 12 34 56 78 ou au +33 6.12.34.56.78."
    assert scrub(text) == ("Écrivez à [e-mail], au [téléphone] ou au [téléphone].", 3)


def test_counts_prices_and_dates_are_not_phone_numbers():
    text = "300 cartes, 10 secondes, 1 200 € par mois, le 18/11/2026, version 2026-11-18."
    assert scrub(text) == (text, 0)


def test_the_author_name_is_replaced_where_it_is_capitalised():
    identity = Identity(author="Léa Petit")
    text = "Bonjour, c'est Léa Petit. LÉA a un petit souci."
    assert scrub(text, identity) == ("Bonjour, c'est [nom] [nom]. [nom] a un petit souci.", 3)


def test_particles_initials_and_longer_words_are_left_alone():
    identity = Identity(author="J. de la Marc")
    text = "Marc de la part de Marcel : la page de J. ne charge pas."
    assert scrub(text, identity) == ("[nom] de la part de Marcel : la page de J. ne charge pas.", 1)


def test_the_company_of_the_email_domain_is_replaced_in_any_spelling():
    identity = Identity(email="lea@mail.acme-studio.fr")
    text = "Chez Acme Studio, comme chez acme-studio et ACMESTUDIO."
    assert scrub(text, identity) == (
        "Chez [entreprise], comme chez [entreprise] et [entreprise].",
        3,
    )


def test_a_company_named_like_its_founder_is_still_scrubbed_as_a_company():
    identity = Identity(author="Zéphyrine Vaudoyer", email="z@vaudoyer-conseil.test")
    text = "Ici Zéphyrine Vaudoyer, de Vaudoyer Conseil."
    assert scrub(text, identity) == ("Ici [nom] [nom], de [entreprise].", 3)


def test_a_free_mail_domain_names_no_company():
    text = "On utilise Gmail et Orange au quotidien."
    identities = (Identity(email="lea@gmail.com"), Identity(email="karim@orange.fr"))
    assert scrub(text, *identities) == (text, 0)


def test_every_author_of_the_batch_is_scrubbed_in_every_text():
    scrubber = Scrubber([Identity(author="Karim"), Identity(author="Inès")], FREE_MAIL_DOMAINS)
    assert scrubber.scrub("Karim et Inès ont le même besoin.") == (
        "[nom] et [nom] ont le même besoin.",
        2,
    )


def test_an_identity_never_shows_in_repr():
    rendering = repr(Identity(author="Léa Petit", email="lea@acme-studio.fr"))
    assert "Léa" not in rendering
    assert "acme" not in rendering
