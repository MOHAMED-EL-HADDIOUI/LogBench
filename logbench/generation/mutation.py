"""Mutation engine for generating test case variations."""

from __future__ import annotations

import random
import re

from logbench.models import EvalItem


class MutationEngine:
    """Mutate existing evaluation cases to expand test coverage."""

    def __init__(self) -> None:
        self.mutation_strategies = [
            self._typo_mutation,
            self._rephrase_mutation,
            self._context_removal_mutation,
            self._negation_mutation,
            self._length_mutation,
            self._language_register_mutation,
        ]

    def mutate(self, item: EvalItem, count: int = 3) -> list[EvalItem]:
        """Apply random mutations to an evaluation item."""
        mutated = []
        strategies = random.sample(
            self.mutation_strategies, min(count, len(self.mutation_strategies))
        )

        for i, strategy in enumerate(strategies):
            new_prompt = strategy(item.prompt)
            if new_prompt != item.prompt:
                mutated.append(EvalItem(
                    id=f"{item.id}_mut_{i}",
                    prompt=new_prompt,
                    expected_behavior=item.expected_behavior,
                    label=item.label,
                    difficulty=item.difficulty,
                    edge_case=True,
                    version=item.version,
                    cluster_id=item.cluster_id,
                ))

        return mutated

    def batch_mutate(self, items: list[EvalItem], mutations_per_item: int = 2) -> list[EvalItem]:
        """Mutate a batch of items."""
        all_mutated = []
        for item in items:
            all_mutated.extend(self.mutate(item, mutations_per_item))
        return all_mutated

    def _typo_mutation(self, text: str) -> str:
        """Introduce random typos."""
        if len(text) < 5:
            return text
        chars = list(text)
        idx = random.randint(0, len(chars) - 1)
        chars[idx] = random.choice("abcdefghijklmnopqrstuvwxyz")
        return "".join(chars)

    def _rephrase_mutation(self, text: str) -> str:
        """Rephrase using templates."""
        templates = [
            "Please help me: {}",
            "I want to know about: {}",
            "Can you tell me: {}",
            "I'm wondering: {}",
            "Question: {}",
        ]
        # Strip common prefixes
        cleaned = re.sub(r"^(how do i|how to|what is|what are|can you)\s+", "", text.lower())
        return random.choice(templates).format(cleaned)

    def _context_removal_mutation(self, text: str) -> str:
        """Remove context words to test minimal input handling."""
        words = text.split()
        if len(words) <= 3:
            return text
        remove_count = random.randint(1, len(words) // 3)
        indices = random.sample(range(len(words)), remove_count)
        return " ".join(w for i, w in enumerate(words) if i not in indices)

    def _negation_mutation(self, text: str) -> str:
        """Add negation to flip intent."""
        negations = ["don't ", "never ", "can't ", "shouldn't ", "won't "]
        neg = random.choice(negations)
        if " " in text:
            words = text.split()
            words.insert(1, neg.rstrip())
            return " ".join(words)
        return f"I {neg}{text}"

    def _length_mutation(self, text: str) -> str:
        """Make significantly shorter or longer."""
        if random.random() < 0.5:
            # Shorter
            words = text.split()
            return " ".join(words[:max(2, len(words) // 3)])
        else:
            # Longer
            return text + " and also provide detailed examples with code snippets and step-by-step instructions"

    def _language_register_mutation(self, text: str) -> str:
        """Change formality level."""
        if random.random() < 0.5:
            # Make informal
            return text.replace("Could you", "hey can you").replace("please", "pls").replace("?", "")
        else:
            # Make formal
            return f"Kindly {text.lower().lstrip('hey ').lstrip('hi ').rstrip('.')}. Thank you."
