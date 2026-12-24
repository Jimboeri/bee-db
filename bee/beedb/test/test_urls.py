"""Card 591: every named route has a fixed address and view.

ROUTES is the single list of every route in the beedb namespace. If a
route is renamed, moved to another address or pointed at another view,
one of these tests fails and names the route.

Adding a route? Add a line here too - test_every_route_is_listed fails
until you do.
"""

from django.contrib.auth import views as auth_views  # type: ignore
from django.test import SimpleTestCase  # type: ignore
from django.urls import Resolver404, resolve, reverse  # type: ignore

from beedb import adminViews, apiViews, honeyViews, profile, queenViews, views
from beedb.test.test_auth_coverage import _beedbRoutes

# name: (URL arguments, expected address, view function or class)
ROUTES = {
    "index": ([], "/beedb/", views.index),
    # Apiaries
    "apDetail": ([1], "/beedb/apiary/1/", views.apDetail),
    "apAdd": ([], "/beedb/apiary/add/", views.apAdd),
    "apMod": ([1], "/beedb/apiary/modify/1/", views.apMod),
    "apPhotoAdd": ([1], "/beedb/apiary/photoAdd/1/", views.apPhotoAdd),
    "apPhotos": ([1], "/beedb/apiary/photos/1/", views.apPhotos),
    "apDiaryAdd": ([1], "/beedb/apiary/adddiary/1/", views.apDiaryAdd),
    "apRetire": ([1], "/beedb/apiary/retire/1/", views.apRetire),
    "apReinstate": ([1], "/beedb/apiary/reinstate/1/", views.apReinstate),
    # Colonies
    "colDetail": ([2], "/beedb/colony/2/", views.colDetail),
    "colAdd": ([1, 3], "/beedb/colony/add/1/3/", views.colAdd),
    "colMod": ([2], "/beedb/colony/modify/2/", views.colMod),
    "colPhotoAdd": ([2], "/beedb/colony/photoAdd/2", views.colPhotoAdd),
    "colPhotos": ([2], "/beedb/colony/photos/2/", views.colPhotos),
    "colMoveChoose": ([2], "/beedb/colony/moveChoose/2/", views.colMoveChoose),
    "colMoveSelect": ([2, 1], "/beedb/colony/moveSelect/2/1/", views.colMoveSelect),
    "colTransfer": ([2], "/beedb/colony/transfer/2/", views.colTransfer),
    "colSplit": ([2], "/beedb/colony/split/2/", views.colSplit),
    "colCombine": ([2], "/beedb/colony/combine/2/", views.colCombine),
    "colCombine1": ([2, 3], "/beedb/colony/combine1/2/3/", views.colCombine1),
    "colCombine2": ([2, 3], "/beedb/colony/combine2/2/3/", views.colCombine2),
    "colDead": ([2], "/beedb/colony/dead/2/", views.colDead),
    "colSwarmed": ([2], "/beedb/colony/swarmed/2/", views.colSwarmed),
    "colQR": ([2], "/beedb/colony/qr/2/", views.colQR),
    "colDiaryAdd": ([2], "/beedb/colony/adddiary/2/", views.colDiaryAdd),
    # Inspections and pictures
    "inspectDetail": ([4], "/beedb/inspection/4/", views.inspectDetail),
    "inspectSummary": (
        [4],
        "/beedb/inspection/summary/4/",
        views.inspectSummary,
    ),
    "inspectMod": ([4], "/beedb/inspection/modify/4/", views.inspectMod),
    "inspectAdd": ([2], "/beedb/inspection/add/2/", views.inspectAdd),
    "inspectDel": ([4], "/beedb/inspection/del/4/", views.inspectDel),
    "inspectPhotoAdd": ([4], "/beedb/inspection/photoAdd/4/", views.inspectPhotoAdd),
    "photoEdit": ([5], "/beedb/picture/edit/5/", views.photoEdit),
    "photoDelete": ([5], "/beedb/picture/delete/5/", views.photoDelete),
    # Reminders
    "diaryDetail": ([6], "/beedb/diary/6/", views.diaryDetail),
    "diaryMod": ([6], "/beedb/diary/modify/6/", views.diaryMod),
    "colDiaryComplete": ([6], "/beedb/diary/complete/6/", views.colDiaryComplete),
    # Varroa treatments
    # Queens (card 18)
    "queenList": ([], "/beedb/queens/", queenViews.queenList),
    "queenAdd": ([], "/beedb/queen/add/", queenViews.queenAdd),
    "queenDetail": ([9], "/beedb/queen/9/", queenViews.queenDetail),
    "queenMod": ([9], "/beedb/queen/modify/9/", queenViews.queenMod),
    "colQueen": ([2], "/beedb/colony/queen/2/", queenViews.colQueen),
    "exAdd": ([1], "/beedb/apiary/extraction/1/", honeyViews.exAdd),
    "colExAdd": ([2], "/beedb/colony/extraction/2/", honeyViews.colExAdd),
    "exDetail": ([8], "/beedb/extraction/8/", honeyViews.exDetail),
    "exMod": ([8], "/beedb/extraction/modify/8/", honeyViews.exMod),
    "exDel": ([8], "/beedb/extraction/del/8/", honeyViews.exDel),
    "honeyReport": ([], "/beedb/honeyReport/", honeyViews.honeyReport),
    "honeyApSeason": (
        [1, 2025],
        "/beedb/honeyReport/1/2025/",
        honeyViews.honeyApSeason,
    ),
    "treatDetail": ([7], "/beedb/treatment/7/", views.treatDetail),
    "treatmentAdd": ([2], "/beedb/treatment/add/2/", views.treatmentAdd),
    "treatMod": ([7], "/beedb/treatment/modify/7/", views.treatMod),
    "treatComplete": ([7], "/beedb/treatment/complete/7/", views.treatComplete),
    # Profile and preferences
    "profileDetail": ([], "/beedb/profile/", profile.profileDetail),
    "profileMod": ([], "/beedb/profileMod/", profile.profileMod),
    "confirmEmail": (["abc:def"], "/beedb/confirmEmail/abc:def/", profile.confirmEmail),
    "change_password": (
        [],
        "/beedb/passwordMod/",
        auth_views.PasswordChangeView,
    ),
    "inspectPrefDetail": ([], "/beedb/inspectPrefDetail/", profile.inspectPrefDetail),
    "inspectPrefMod": ([], "/beedb/inspectPrefMod/", profile.inspectPrefMod),
    "commsPrefDetail": ([], "/beedb/commsPrefDetail/", profile.commsPrefDetail),
    "commsPrefMod": ([], "/beedb/commsPrefMod/", profile.commsPrefMod),
    "queenPrefDetail": ([], "/beedb/queenPrefDetail/", profile.queenPrefDetail),
    "apiAccess": ([], "/beedb/apiAccess/", profile.apiAccess),
    # Reports
    "reports": ([], "/beedb/reports/", views.reports),
    "purchSales": ([], "/beedb/purch/", views.purchSales),
    "colReportChoose": ([], "/beedb/colReportChoose/", views.colReportChoose),
    "colReport": ([2, 3], "/beedb/colReport/2/3", views.colReport),
    "apReportChoose": ([], "/beedb/apReportChoose/", views.apReportChoose),
    "apReport": ([1, 3], "/beedb/apReport/1/3", views.apReport),
    # Feedback
    "fbIndex": ([], "/beedb/fbIndex/", views.feedbackIndex),
    "userfbAdd": ([], "/beedb/fbAdd/", views.userFeedbackAdd),
    "userfbView": ([8], "/beedb/fbView/8", views.userFeedbackView),
    "adminfbMod": ([8], "/beedb/fbMod/8", views.adminFeedbackMod),
    # App admin
    "adminMenu": ([], "/beedb/adminIndex/", adminViews.adminMenu),
    "admBeekeepers": ([], "/beedb/adminBeekeepers/", adminViews.admBeekeepers),
    # Accounts
    "logout": ([], "/beedb/logout/", views.logout),
    "login": ([], "/beedb/login/", views.login),
    "signup": ([], "/beedb/signup/", views.signup),
    "activate": (["uid", "tok"], "/beedb/activate/uid/tok/", views.activate_account),
    "password_reset": (
        [],
        "/beedb/password-reset/",
        auth_views.PasswordResetView,
    ),
    "password_reset_done": (
        [],
        "/beedb/password-reset/password_reset_done/",
        auth_views.PasswordResetDoneView,
    ),
    "password_reset_confirm": (
        ["uid", "tok"],
        "/beedb/password-confirm/uid/tok/",
        auth_views.PasswordResetConfirmView,
    ),
    "password_reset_complete": (
        ["uid", "tok"],
        "/beedb/password-confirm/uid/tok/password_reset_complete",
        auth_views.PasswordResetCompleteView,
    ),
    # API
    "api-summary": ([], "/beedb/api/me/", apiViews.apiSummary),
    "api-apiary-list": ([], "/beedb/api/apiaries/", apiViews.apiApiaryList),
    "api-apiary-detail": ([1], "/beedb/api/apiaries/1/", apiViews.apiApiaryDetail),
    "api-colony-list": ([], "/beedb/api/colonies/", apiViews.apiColonyList),
    "api-extraction-list": ([], "/beedb/api/extractions/", apiViews.apiExtractionList),
    "api-extraction-detail": (
        [8],
        "/beedb/api/extractions/8/",
        apiViews.apiExtractionDetail,
    ),
    "api-honey": ([], "/beedb/api/honey/", apiViews.apiHoney),
    "api-queen-list": ([], "/beedb/api/queens/", apiViews.apiQueenList),
    "api-queen-detail": ([3], "/beedb/api/queens/3/", apiViews.apiQueenDetail),
    "api-colony-detail": ([2], "/beedb/api/colonies/2/", apiViews.apiColonyDetail),
    "api-treatementType-list": (
        [],
        "/beedb/api/treatmentType/",
        apiViews.treatmentType_list,
    ),
    "api-treatementType-view": (
        [9],
        "/beedb/api/treatmentType/view/9",
        apiViews.treatmentType_view,
    ),
    "api-treatementType-byName": (
        [],
        "/beedb/api/treatmentType/viewByName/",
        apiViews.treatmentType_byName,
    ),
}


def _assertView(test, match, view):
    """The URL runs the view: the same function, or a class's as_view()."""
    if isinstance(view, type):
        test.assertIs(match.func.view_class, view)
    else:
        test.assertIs(match.func, view)


class UrlTests(SimpleTestCase):
    def test_every_route_is_listed(self):
        names = {name for name, _ in _beedbRoutes()}
        self.assertEqual(names - set(ROUTES), set(), "routes missing from ROUTES")
        self.assertEqual(set(ROUTES) - names, set(), "ROUTES lists unknown routes")

    def test_reverse_gives_expected_address(self):
        for name, (args, path, _) in ROUTES.items():
            with self.subTest(route=name):
                self.assertEqual(reverse(f"beedb:{name}", args=args), path)

    def test_address_resolves_to_route_and_view(self):
        for name, (_, path, view) in ROUTES.items():
            with self.subTest(route=name):
                match = resolve(path)
                self.assertEqual(match.view_name, f"beedb:{name}")
                _assertView(self, match, view)

    def test_parameters_reach_the_view(self):
        match = resolve("/beedb/colony/combine1/12/34/")
        self.assertEqual(match.kwargs, {"col1_ref": 12, "col2_ref": 34})
        match = resolve("/beedb/apReport/5/2")
        self.assertEqual(match.kwargs, {"ap_ref": 5, "duration": 2})

    def test_non_numeric_ids_do_not_match(self):
        for path in ("/beedb/apiary/abc/", "/beedb/colony/x/", "/beedb/fbView/x"):
            with self.subTest(path=path):
                with self.assertRaises(Resolver404):
                    resolve(path)
