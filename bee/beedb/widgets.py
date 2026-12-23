from django.forms import DateInput


class NativeDateInput(DateInput):
    """The browser's own date box (card 941): a calendar on desktop and the
    phone's date picker on mobile. The browser shows the date in the
    user's local style, but the value is always YYYY-MM-DD, so the widget
    must always write that format whatever the locale."""

    input_type = "date"

    def __init__(self, attrs=None, format=None):
        super().__init__(attrs, format=format or "%Y-%m-%d")
