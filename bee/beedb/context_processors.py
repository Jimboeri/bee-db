import os


def global_settings(request):
    # isDev = (getattr(settings, "IS_DEV_ENV", False),)  # Defaults to False if not set

    matomoId = os.environ.get("MATOMO_SITE_ID", "0")
    # logging.info(f"MATOMO_SITE_ID: {matomoId}")

    if matomoId == "5":
        envMsg = "DEVELOPMENT"
    else:
        envMsg = ""
    return {
        "ENV_MSG": envMsg,
        "MATOMO_ID": matomoId,
    }


def queen_settings(request):
    """trackQueens for every template: show queen pages and fields only to
    beekeepers who turned queen tracking on (card 18)."""
    from .queens import queensEnabled

    return {"trackQueens": queensEnabled(getattr(request, "user", None))}
