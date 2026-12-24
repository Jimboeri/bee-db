from django.urls import path, reverse_lazy  # type: ignore
from django.contrib.auth import views as auth_views  # type: ignore


from . import views, profile, adminViews, apiViews, forms, honeyViews, queenViews

app_name = "beedb"
urlpatterns = [
    path("", views.index, name="index"),
    # Apiary views
    path("apiary/<int:ap_ref>/", views.apDetail, name="apDetail"),
    path("apiary/add/", views.apAdd, name="apAdd"),
    path("apiary/modify/<int:ap_ref>/", views.apMod, name="apMod"),
    path("apiary/photoAdd/<int:ap_ref>/", views.apPhotoAdd, name="apPhotoAdd"),
    path("apiary/photos/<int:ap_ref>/", views.apPhotos, name="apPhotos"),
    path("apiary/adddiary/<int:ap_ref>/", views.apDiaryAdd, name="apDiaryAdd"),
    path("apiary/retire/<int:ap_ref>/", views.apRetire, name="apRetire"),
    path("apiary/reinstate/<int:ap_ref>/", views.apReinstate, name="apReinstate"),
    # Colony views
    path("colony/<int:col_ref>/", views.colDetail, name="colDetail"),
    path("colony/add/<int:ap_ref>/<int:col_add_type>/", views.colAdd, name="colAdd"),
    path("colony/modify/<int:col_ref>/", views.colMod, name="colMod"),
    path("colony/photoAdd/<int:col_ref>", views.colPhotoAdd, name="colPhotoAdd"),
    path("colony/photos/<int:col_ref>/", views.colPhotos, name="colPhotos"),
    path("colony/moveChoose/<int:col_ref>/", views.colMoveChoose, name="colMoveChoose"),
    path(
        "colony/moveSelect/<int:col_ref>/<int:ap_ref>/",
        views.colMoveSelect,
        name="colMoveSelect",
    ),
    path("colony/transfer/<int:col_ref>/", views.colTransfer, name="colTransfer"),
    path("colony/split/<int:col_ref>/", views.colSplit, name="colSplit"),
    path("colony/combine/<int:col_ref>/", views.colCombine, name="colCombine"),
    path(
        "colony/combine1/<int:col1_ref>/<int:col2_ref>/",
        views.colCombine1,
        name="colCombine1",
    ),
    path(
        "colony/combine2/<int:col1_ref>/<int:col2_ref>/",
        views.colCombine2,
        name="colCombine2",
    ),
    path("colony/dead/<int:col_ref>/", views.colDead, name="colDead"),
    path("colony/swarmed/<int:col_ref>/", views.colSwarmed, name="colSwarmed"),
    path("colony/qr/<int:col_ref>/", views.colQR, name="colQR"),
    path("colony/adddiary/<int:col_ref>/", views.colDiaryAdd, name="colDiaryAdd"),
    path("inspection/<int:ins_ref>/", views.inspectDetail, name="inspectDetail"),
    path(
        "inspection/summary/<int:ins_ref>/",
        views.inspectSummary,
        name="inspectSummary",
    ),
    path("inspection/modify/<int:ins_ref>/", views.inspectMod, name="inspectMod"),
    path("inspection/add/<int:col_ref>/", views.inspectAdd, name="inspectAdd"),
    path("inspection/del/<int:ins_ref>/", views.inspectDel, name="inspectDel"),
    path(
        "inspection/photoAdd/<int:ins_ref>/",
        views.inspectPhotoAdd,
        name="inspectPhotoAdd",
    ),
    path("picture/edit/<int:pic_ref>/", views.photoEdit, name="photoEdit"),
    path("picture/delete/<int:pic_ref>/", views.photoDelete, name="photoDelete"),
    path("diary/<int:diary_ref>/", views.diaryDetail, name="diaryDetail"),
    path("diary/modify/<int:diary_ref>/", views.diaryMod, name="diaryMod"),
    path(
        "diary/complete/<int:diary_ref>/",
        views.colDiaryComplete,
        name="colDiaryComplete",
    ),
    # Varroa treatment URL's
    # Queens (card 18)
    path("queens/", queenViews.queenList, name="queenList"),
    path("queen/add/", queenViews.queenAdd, name="queenAdd"),
    path("queen/<int:queen_ref>/", queenViews.queenDetail, name="queenDetail"),
    path("queen/modify/<int:queen_ref>/", queenViews.queenMod, name="queenMod"),
    path("colony/queen/<int:col_ref>/", queenViews.colQueen, name="colQueen"),
    # Honey extraction (card 337)
    path("apiary/extraction/<int:ap_ref>/", honeyViews.exAdd, name="exAdd"),
    path("colony/extraction/<int:col_ref>/", honeyViews.colExAdd, name="colExAdd"),
    path("extraction/<int:ex_ref>/", honeyViews.exDetail, name="exDetail"),
    path("extraction/modify/<int:ex_ref>/", honeyViews.exMod, name="exMod"),
    path("extraction/del/<int:ex_ref>/", honeyViews.exDel, name="exDel"),
    path("honeyReport/", honeyViews.honeyReport, name="honeyReport"),
    path(
        "honeyReport/<int:ap_ref>/<int:year>/",
        honeyViews.honeyApSeason,
        name="honeyApSeason",
    ),
    path("treatment/<int:treat_ref>/", views.treatDetail, name="treatDetail"),
    path("treatment/add/<int:col_ref>/", views.treatmentAdd, name="treatmentAdd"),
    path("treatment/modify/<int:treat_ref>/", views.treatMod, name="treatMod"),
    path(
        "treatment/complete/<int:treat_ref>/", views.treatComplete, name="treatComplete"
    ),
    path("profile/", profile.profileDetail, name="profileDetail"),
    path("profileMod/", profile.profileMod, name="profileMod"),
    path("confirmEmail/<str:token>/", profile.confirmEmail, name="confirmEmail"),
    path(
        "passwordMod/",
        auth_views.PasswordChangeView.as_view(
            template_name="beedb/profile/change_password.html", success_url="/beedb/"
        ),
        name="change_password",
    ),
    path("inspectPrefDetail/", profile.inspectPrefDetail, name="inspectPrefDetail"),
    path("inspectPrefMod/", profile.inspectPrefMod, name="inspectPrefMod"),
    path("commsPrefDetail/", profile.commsPrefDetail, name="commsPrefDetail"),
    path("commsPrefMod/", profile.commsPrefMod, name="commsPrefMod"),
    path("queenPrefDetail/", profile.queenPrefDetail, name="queenPrefDetail"),
    path("apiAccess/", profile.apiAccess, name="apiAccess"),
    # Displays reports
    path("reports/", views.reports, name="reports"),
    path("purch/", views.purchSales, name="purchSales"),
    path("colReportChoose/", views.colReportChoose, name="colReportChoose"),
    path("colReport/<int:col_ref>/<int:duration>", views.colReport, name="colReport"),
    path("apReportChoose/", views.apReportChoose, name="apReportChoose"),
    path("apReport/<int:ap_ref>/<int:duration>", views.apReport, name="apReport"),
    # Feedback section
    path("fbIndex/", views.feedbackIndex, name="fbIndex"),
    path("fbAdd/", views.userFeedbackAdd, name="userfbAdd"),
    path("fbView/<int:fb_ref>", views.userFeedbackView, name="userfbView"),
    path("fbMod/<int:fb_ref>", views.adminFeedbackMod, name="adminfbMod"),
    # Admin section
    path("adminIndex/", adminViews.adminMenu, name="adminMenu"),
    path("adminBeekeepers/", adminViews.admBeekeepers, name="admBeekeepers"),
    path("logout/", views.logout, name="logout"),
    path("login/", views.login, name="login"),
    path("signup/", views.signup, name="signup"),
    path(
        "activate/<uidb64>/<token>/",
        views.activate_account,
        name="activate",
    ),
    path(
        "password-reset/",
        auth_views.PasswordResetView.as_view(
            template_name="accounts/password_reset.html",
            form_class=forms.MessagePasswordResetForm,  # sent by background.py
            email_template_name="accounts/email/password_reset_email.txt",
            html_email_template_name="accounts/email/password_reset_email.html",
            subject_template_name="accounts/email/password_reset_subject.txt",
            success_url=reverse_lazy("beedb:password_reset_done"),
        ),
        name="password_reset",
    ),
    path(
        "password-reset/password_reset_done/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="accounts/password_reset_done.html",
        ),
        name="password_reset_done",
    ),
    path(
        "password-confirm/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="accounts/password_reset_confirm.html",
            success_url="password_reset_complete",
        ),
        name="password_reset_confirm",
    ),
    path(
        "password-confirm/<uidb64>/<token>/password_reset_complete",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="accounts/password_reset_complete.html"
        ),
        name="password_reset_complete",
    ),
    # API URL's
    # Card 141: read-only API for the beekeeper's own data.
    path("api/me/", apiViews.apiSummary, name="api-summary"),
    path("api/apiaries/", apiViews.apiApiaryList, name="api-apiary-list"),
    path(
        "api/apiaries/<int:ap_ref>/",
        apiViews.apiApiaryDetail,
        name="api-apiary-detail",
    ),
    path("api/colonies/", apiViews.apiColonyList, name="api-colony-list"),
    path("api/extractions/", apiViews.apiExtractionList, name="api-extraction-list"),
    path(
        "api/extractions/<int:ex_ref>/",
        apiViews.apiExtractionDetail,
        name="api-extraction-detail",
    ),
    path("api/honey/", apiViews.apiHoney, name="api-honey"),
    path("api/queens/", apiViews.apiQueenList, name="api-queen-list"),
    path(
        "api/queens/<int:queen_ref>/",
        apiViews.apiQueenDetail,
        name="api-queen-detail",
    ),
    path(
        "api/colonies/<int:col_ref>/",
        apiViews.apiColonyDetail,
        name="api-colony-detail",
    ),
    path(
        "api/treatmentType/",
        apiViews.treatmentType_list,
        name="api-treatementType-list",
    ),
    path(
        "api/treatmentType/view/<int:treatType_ref>",
        apiViews.treatmentType_view,
        name="api-treatementType-view",
    ),
    path(
        "api/treatmentType/viewByName/",
        apiViews.treatmentType_byName,
        name="api-treatementType-byName",
    ),
]
