import api from "./api";

export async function getPoints() {
  const res = await api.get("/reseau/points/");
  return res.data;
}

export async function creerPoint(payload) {
  const res = await api.post("/reseau/points/", payload);
  return res.data;
}

export async function supprimerPoint(id) {
  await api.delete(`/reseau/points/${id}/`);
}

export async function getTroncons(filtres = {}) {
  const params = new URLSearchParams();
  Object.entries(filtres).forEach(([cle, valeur]) => {
    if (valeur !== "" && valeur !== null && valeur !== undefined) params.set(cle, valeur);
  });
  const res = await api.get(`/reseau/troncons/?${params.toString()}`);
  return res.data;
}

export async function creerTroncon(payload) {
  const res = await api.post("/reseau/troncons/", payload);
  return res.data;
}

export async function modifierTroncon(id, payload) {
  const res = await api.patch(`/reseau/troncons/${id}/`, payload);
  return res.data;
}

export async function supprimerTroncon(id) {
  await api.delete(`/reseau/troncons/${id}/`);
}

export async function fermerTroncon(id) {
  const res = await api.post(`/reseau/troncons/${id}/fermer/`);
  return res.data;
}

export async function rouvrirTroncon(id) {
  const res = await api.post(`/reseau/troncons/${id}/rouvrir/`);
  return res.data;
}