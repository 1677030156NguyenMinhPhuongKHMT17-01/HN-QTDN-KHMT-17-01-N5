from odoo import api, models

from . import gemini_protocol


class ItSolutionAiClient(models.AbstractModel):
    _name = "it.solution.ai.client"
    _description = "Trình kết nối API AI (Gemini và OpenAI-compatible)"

    @api.model
    def _config_param(self, key):
        return (
            self.env["ir.config_parameter"]
            .sudo()
            .get_str("it_solution_crm.%s" % key)
        )

    @api.model
    def _get_ai_config(self, overrides=None):
        overrides = overrides or {}
        provider = (
            overrides["provider"]
            if "provider" in overrides and overrides["provider"] is not None
            else self._config_param("ai_provider")
        )
        endpoint = (
            overrides["endpoint"]
            if "endpoint" in overrides and overrides["endpoint"] is not None
            else self._config_param("ai_endpoint")
        )
        api_key = (
            overrides["api_key"]
            if "api_key" in overrides and overrides["api_key"] is not None
            else self._config_param("ai_api_key")
        )
        model = (
            overrides["model"]
            if "model" in overrides and overrides["model"] is not None
            else self._config_param("ai_model")
        )
        return gemini_protocol.resolve_ai_config(
            provider=provider,
            endpoint=endpoint,
            api_key=api_key,
            model=model,
        )

    @api.model
    def _is_configured(self, overrides=None):
        return bool(self._get_ai_config(overrides=overrides)["configured"])

    @api.model
    def _get_provider_badge(self, overrides=None):
        cfg = self._get_ai_config(overrides=overrides)
        if not cfg["configured"]:
            return "Dữ liệu trực tiếp"
        if cfg["mode"] == gemini_protocol.PROVIDER_GEMINI:
            return "Gemini (%s)" % cfg["model"]
        return "AI ngoài (%s)" % cfg["model"]

    @api.model
    def _call_chat(
        self,
        system_prompt,
        user_prompt,
        history_messages=None,
        timeout=25,
        post_fn=None,
        overrides=None,
    ):
        cfg = self._get_ai_config(overrides=overrides)
        if not cfg["configured"]:
            return False, False
        return gemini_protocol.call_ai_chat(
            cfg,
            system_prompt,
            user_prompt,
            history_messages=history_messages,
            timeout=timeout,
            post_fn=post_fn,
        )

    @api.model
    def _call_json(
        self,
        system_prompt,
        user_prompt,
        timeout=25,
        post_fn=None,
        overrides=None,
    ):
        cfg = self._get_ai_config(overrides=overrides)
        if not cfg["configured"]:
            return False, False
        return gemini_protocol.call_ai_json(
            cfg,
            system_prompt,
            user_prompt,
            timeout=timeout,
            post_fn=post_fn,
        )

    @api.model
    def _test_connection(self, overrides=None, post_fn=None):
        cfg = self._get_ai_config(overrides=overrides)
        return gemini_protocol.test_ai_connection(cfg, timeout=15, post_fn=post_fn)
