"""The engines a server can use: the local model (server/analyzer.py) and one cloud agent (server/agents.py). A module of
its own, above both: made in analyzer.py, it imported the agents inside a function, as agents.py imports analyzer.py."""
from __future__ import annotations

import logging
from dataclasses import dataclass

from .agents import make_agent
from .analyzer import LocalLlmAnalyzer, MockAnalyzer, MockLocal

log = logging.getLogger("sidenote.analyzer")   # the engines' lines, as they were written from there


@dataclass
class Engines:
    """The engines this server can use: the local model and one cloud agent (server/agents.py); which one solves what
    is decided per problem by the settings (server/pipeline.py)."""
    local: object | None
    agent: object | None


def make_engines(cfg) -> Engines:
    if cfg.analyzer == "mock":
        log.info("engines: mock local + mock agent (no network)")
        return Engines(MockLocal(), MockAnalyzer())
    local = LocalLlmAnalyzer(cfg) if cfg.analyzer == "local" and cfg.local_url else None
    agent = make_agent(cfg)
    log.info("engines: local=%s (%s) agent=%s (model %s)", "on" if local else "off", cfg.local_url if local else "-",
             cfg.agent, cfg.agent_model or "its own default")
    return Engines(local, agent)


def make_analyzer(cfg):
    """One engine for the one-shot tools (server/probe.py): the local model in local mode, else the cloud agent."""
    e = make_engines(cfg)
    return e.local if cfg.analyzer in ("local", "mock") and e.local is not None else e.agent
