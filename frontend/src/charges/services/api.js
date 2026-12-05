/** Client HTTP M0 — fiches de voeux et affectation des charges (`/api/v1/charges`). */
import { request } from "../../services/api";

const qs = (params = {}) => {
  const clean = Object.fromEntries(
    Object.entries(params).filter(([, value]) => value !== undefined && value !== null && value !== ""),
  );
  const query = new URLSearchParams(clean).toString();
  return query ? `?${query}` : "";
};

const results = (data) => (Array.isArray(data) ? data : data?.results || []);

export const chargesApi = {
  campaigns: (params) => request(`/charges/campaigns/${qs(params)}`).then(results),
  createCampaign: (body) => request("/charges/campaigns/", { method: "POST", body }),
  campaign: (id) => request(`/charges/campaigns/${id}/`),
  closeCampaign: (id) => request(`/charges/campaigns/${id}/close/`, { method: "POST", body: {} }),
  remind: (id) => request(`/charges/campaigns/${id}/remind/`, { method: "POST", body: {} }),

  needs: (id) => request(`/charges/campaigns/${id}/needs/`).then(results),
  addNeed: (id, body) => request(`/charges/campaigns/${id}/needs/`, { method: "POST", body }),

  mySheet: (id) => request(`/charges/campaigns/${id}/wishes/`),
  saveWishes: (id, body) => request(`/charges/campaigns/${id}/wishes/`, { method: "POST", body }),
  sheets: (id) => request(`/charges/campaigns/${id}/sheets/`),

  generate: (id) => request(`/charges/campaigns/${id}/generate/`, { method: "POST", body: {} }),
  proposals: (id) => request(`/charges/campaigns/${id}/proposals/`).then(results),
  adjustProposal: (proposalId, body) =>
    request(`/charges/proposals/${proposalId}/`, { method: "PATCH", body }),
  confirm: (id, ids = []) =>
    request(`/charges/campaigns/${id}/confirm/`, { method: "POST", body: { ids } }),
  assign: (id, body) => request(`/charges/campaigns/${id}/assign/`, { method: "POST", body }),
  candidates: (id) => request(`/charges/campaigns/${id}/candidates/`).then(results),
  dashboard: (id) => request(`/charges/campaigns/${id}/dashboard/`),
  myProposals: () => request("/charges/my-proposals/").then(results),

  // Socle P1 pour les listes de choix
  departments: () => request(`/departments/${qs({ page_size: 100 })}`).then(results),
  academicYears: () => request(`/academic-years/${qs({ page_size: 100 })}`).then(results),
  modules: () => request(`/modules/${qs({ page_size: 500 })}`).then(results),
};

export default chargesApi;
