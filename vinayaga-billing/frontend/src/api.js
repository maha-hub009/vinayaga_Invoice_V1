import axios from "axios";

// Session auth: send cookies, and echo Django's CSRF cookie as a header.
const api = axios.create({
  baseURL: "/api",
  withCredentials: true,
  xsrfCookieName: "csrftoken",
  xsrfHeaderName: "X-CSRFToken",
});

export default api;
