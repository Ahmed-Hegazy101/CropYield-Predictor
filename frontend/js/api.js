(() => {
  const API_BASE = "/api";

  class ApiError extends Error {
    constructor(message, code = "request_failed", status = 0) {
      super(message);
      this.name = "ApiError";
      this.code = code;
      this.status = status;
    }
  }

  async function request(path, options = {}) {
    const response = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers: { "Content-Type": "application/json", ...options.headers },
    });

    let body;
    try {
      body = await response.json();
    } catch {
      throw new Error("The server returned an unreadable response.");
    }

    if (!response.ok) {
      const error = body.error;
      const details = error?.details?.map((item) => item.message).join(" ");
      throw new ApiError(details || error?.message || "The request could not be completed.", error?.code, response.status);
    }
    return body;
  }

  window.cropApi = {
    getMetadata: () => request("/metadata"),
    predict: (payload) => request("/predict", { method: "POST", body: JSON.stringify(payload) }),
    signup: (payload) => request("/auth/signup", { method: "POST", body: JSON.stringify(payload) }),
    verifyEmail: (payload) => request("/auth/verify-email", { method: "POST", body: JSON.stringify(payload) }),
    resendVerification: (payload) => request("/auth/resend-verification", { method: "POST", body: JSON.stringify(payload) }),
    login: (payload) => request("/auth/login", { method: "POST", body: JSON.stringify(payload) }),
    me: () => request("/auth/me"),
    logout: () => request("/auth/logout", { method: "POST" }),
    history: (limit = 50, offset = 0) => request(`/history?limit=${limit}&offset=${offset}`),
    billingStatus: () => request("/billing/status"),
    demoUpgrade: (paymentMethod) => request("/billing/demo-upgrade", { method: "POST", body: JSON.stringify({ payment_method: paymentMethod }) }),
    requestPasswordReset: (payload) => request("/auth/password-reset/request", { method: "POST", body: JSON.stringify(payload) }),
    resetPassword: (payload) => request("/auth/password-reset/complete", { method: "POST", body: JSON.stringify(payload) }),
  };
})();
