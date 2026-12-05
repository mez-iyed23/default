"""URLs M0 - fiches de voeux et affectation des charges."""
from django.urls import path

from . import views

urlpatterns = [
    path("campaigns/", views.CampaignListCreateView.as_view(), name="charges-campaign-list"),
    path("campaigns/<int:pk>/", views.CampaignDetailView.as_view(), name="charges-campaign-detail"),
    path("campaigns/<int:pk>/close/", views.CampaignCloseView.as_view(), name="charges-campaign-close"),
    path("campaigns/<int:pk>/remind/", views.CampaignRemindView.as_view(), name="charges-campaign-remind"),
    path("campaigns/<int:pk>/needs/", views.NeedListCreateView.as_view(), name="charges-campaign-needs"),
    path("campaigns/<int:pk>/wishes/", views.CampaignWishView.as_view(), name="charges-campaign-wishes"),
    path("campaigns/<int:pk>/sheets/", views.WishListView.as_view(), name="charges-campaign-sheets"),
    path("campaigns/<int:pk>/generate/", views.CampaignGenerateView.as_view(), name="charges-campaign-generate"),
    path("campaigns/<int:pk>/proposals/", views.ProposalListView.as_view(), name="charges-campaign-proposals"),
    path("campaigns/<int:pk>/confirm/", views.CampaignConfirmView.as_view(), name="charges-campaign-confirm"),
    path("campaigns/<int:pk>/assign/", views.CampaignDirectAssignView.as_view(), name="charges-campaign-assign"),
    path("campaigns/<int:pk>/dashboard/", views.CampaignDashboardView.as_view(), name="charges-campaign-dashboard"),
    path("campaigns/<int:pk>/candidates/", views.CandidateListView.as_view(), name="charges-campaign-candidates"),
    path("proposals/<int:pk>/", views.ProposalDetailView.as_view(), name="charges-proposal-detail"),
    path("my-proposals/", views.MyProposalsView.as_view(), name="charges-my-proposals"),
]
