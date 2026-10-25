"""A knowledge assistant over the project's own published record (steps 28 and 31 to 33).

Answers questions about Project Shironeko from its documents and registers, with the passage or
register field each answer rests on. Retrieval runs offline; the assistant reads its own answer
from what it retrieves -- the figure, the yes or no, the finding -- or says the record does not
say (answer). What a correct result is, and the questions it is measured on, are defined
precisely (evaluation); what it runs it chooses for itself on a development set and adopts only
when a sealed set it never trains on says it is no worse (train). With an Anthropic API key set,
Claude writes the answer from the retrieved passages and cites them, behind guardrails on what is
sent and what comes back (guardrails).

    python -m shironeko.assistant "Why does the product rank on probability?"
"""

from shironeko.assistant.rag import Answer, Assistant, claude_configured

__all__ = ["Answer", "Assistant", "claude_configured"]
