"""
Grammar Correction Tool
========================
Accepts text typed by the USER at runtime and corrects it.
"""
import re
from dataclasses import dataclass, field
from typing import List


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class Correction:
    original: str
    suggestion: str
    start: int
    end: int
    error_type: str
    message: str


@dataclass
class CorrectionResult:
    original_text: str
    corrected_text: str
    corrections: List[Correction] = field(default_factory=list)

    def summary(self) -> str:
        lines = [f"Original : {self.original_text}",
                 f"Corrected: {self.corrected_text}",
                 f"Found {len(self.corrections)} issue(s):"]
        for c in self.corrections:
            lines.append(
                f"  - [{c.error_type}] '{c.original}' -> '{c.suggestion}' "
                f"(pos {c.start}-{c.end}): {c.message}"
            )
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Rule-based engine (fast, deterministic, no external dependencies)
# ---------------------------------------------------------------------------

class RuleBasedChecker:
    """
    Collection of regex-driven grammar rules. Each rule is a tuple of:
    (compiled_pattern, replacement_fn_or_str, error_type, message)
    """

    def __init__(self):
        self.rules = self._build_rules()

    def _build_rules(self):
        rules = []

        # --- Common confusions / contractions ---
        rules.append((
            re.compile(r"\bits\s+a\b", re.IGNORECASE),
            lambda m: self._match_case(m.group(0), "it's a"),
            "word_confusion",
            "'its' (possessive) confused with 'it's' (it is)."
        ))
        rules.append((
            re.compile(r"\byour\s+welcome\b", re.IGNORECASE),
            lambda m: self._match_case(m.group(0), "you're welcome"),
            "word_confusion",
            "'your' (possessive) confused with 'you're' (you are)."
        ))
        rules.append((
            re.compile(r"\bthere\s+going\b", re.IGNORECASE),
            lambda m: self._match_case(m.group(0), "they're going"),
            "word_confusion",
            "'there' confused with 'they're' (they are)."
        ))
        rules.append((
            re.compile(r"\bcould\s+of\b", re.IGNORECASE),
            lambda m: self._match_case(m.group(0), "could have"),
            "verb_form",
            "'could of' is a common misspelling of 'could have'."
        ))
        rules.append((
            re.compile(r"\bshould\s+of\b", re.IGNORECASE),
            lambda m: self._match_case(m.group(0), "should have"),
            "verb_form",
            "'should of' is a common misspelling of 'should have'."
        ))
        rules.append((
            re.compile(r"\bwould\s+of\b", re.IGNORECASE),
            lambda m: self._match_case(m.group(0), "would have"),
            "verb_form",
            "'would of' is a common misspelling of 'would have'."
        ))

        # --- Subject-verb agreement (simple, common patterns) ---
        rules.append((
            re.compile(r"\b(he|she|it)\s+(don't)\b", re.IGNORECASE),
            lambda m: f"{m.group(1)} doesn't",
            "subject_verb_agreement",
            "Use 'doesn't' with third-person singular subjects (he/she/it)."
        ))
        rules.append((
            re.compile(r"\b(I|you|we|they)\s+(doesn't)\b", re.IGNORECASE),
            lambda m: f"{m.group(1)} don't",
            "subject_verb_agreement",
            "Use 'don't' with I/you/we/they."
        ))
        rules.append((
            re.compile(r"\b(he|she|it)\s+(has\s+went)\b", re.IGNORECASE),
            lambda m: f"{m.group(1)} has gone",
            "verb_form",
            "'has went' should be 'has gone' (past participle)."
        ))
        rules.append((
            re.compile(r"\b(he|she|it)\s+(have\s+went)\b", re.IGNORECASE),
            lambda m: f"{m.group(1)} has gone",
            "verb_form",
            "Third-person singular subjects take 'has gone', not 'have went'."
        ))

        # --- Article errors (a/an) ---
        rules.append((
            re.compile(r"\ba\s+([aeiouAEIOU]\w*)"),
            lambda m: f"an {m.group(1)}",
            "article_usage",
            "Use 'an' before words starting with a vowel sound."
        ))
        rules.append((
            re.compile(r"\ban\s+([^aeiouAEIOU\s]\w*)"),
            lambda m: f"a {m.group(1)}",
            "article_usage",
            "Use 'a' before words starting with a consonant sound."
        ))

        # --- Double negatives (flagged only, not auto-corrected) ---
        rules.append((
            re.compile(r"\b(don't|doesn't|didn't|can't|won't)\s+(\w+\s+)?no\b", re.IGNORECASE),
            None,
            "double_negative",
            "Possible double negative detected; consider rephrasing."
        ))

        # --- Repeated word (e.g., "the the") ---
        rules.append((
            re.compile(r"\b(\w+)\s+\1\b", re.IGNORECASE),
            lambda m: m.group(1),
            "repeated_word",
            "Duplicate word detected."
        ))

        # --- Spacing / punctuation ---
        rules.append((
            re.compile(r"\s+([,.!?;:])"),
            lambda m: m.group(1),
            "punctuation_spacing",
            "Remove space before punctuation."
        ))
        rules.append((
            re.compile(r"([,.!?;:])(?=[A-Za-z])"),
            lambda m: f"{m.group(1)} ",
            "punctuation_spacing",
            "Add space after punctuation."
        ))
        rules.append((
            re.compile(r"\s{2,}"),
            lambda m: " ",
            "extra_whitespace",
            "Collapse multiple spaces into one."
        ))
        # --- Preposition errors (common fixed collocations) ---
        preposition_fixes = [
            (r"\bmarried\s+with\b", "married to", "'married' takes 'to', not 'with'."),
            (r"\bgood\s+in\b", "good at", "'good' takes 'at' when referring to skill (e.g., 'good at math')."),
            (r"\bdepend\s+of\b", "depend on", "'depend' takes 'on', not 'of'."),
            (r"\bdepends\s+of\b", "depends on", "'depends' takes 'on', not 'of'."),
            (r"\binterested\s+of\b", "interested in", "'interested' takes 'in', not 'of'."),
            (r"\bdiscuss\s+about\b", "discuss", "'discuss' is transitive and should not be followed by 'about'."),
            (r"\bexplain\s+about\b", "explain", "'explain' does not usually take 'about' before its object."),
            (r"\barrive\s+to\b", "arrive at", "'arrive' takes 'at' (a place) or 'in' (a city/country), not 'to'."),
            (r"\bcapable\s+to\b", "capable of", "'capable' takes 'of', not 'to'."),
            (r"\bcongratulate\s+for\b", "congratulate on", "'congratulate' takes 'on', not 'for'."),
            (r"\bdifferent\s+than\b", "different from", "'different' conventionally takes 'from' (British/formal usage); 'than' is common informally."),
            (r"\blisten\s+music\b", "listen to music", "'listen' requires 'to' before its object."),
            (r"\bdependent\s+of\b", "dependent on", "'dependent' takes 'on', not 'of'."),
            (r"\bconsists\s+in\b", "consists of", "'consists' typically takes 'of', not 'in'."),
        ]
        for pat, repl_text, msg in preposition_fixes:
            rules.append((
                re.compile(pat, re.IGNORECASE),
                (lambda r=repl_text: (lambda m: self._match_case(m.group(0), r)))(),
                "preposition_usage",
                msg
            ))

        # --- Conjunction errors ---
        rules.append((
            re.compile(r"\balthough\b(.*?),?\s*\bbut\b", re.IGNORECASE),
            lambda m: f"Although{m.group(1)},",
            "conjunction_redundancy",
            "Don't use both 'although' and 'but' in the same sentence; pick one."
        ))
        rules.append((
            re.compile(r"\beven though\b(.*?),?\s*\bbut\b", re.IGNORECASE),
            lambda m: f"Even though{m.group(1)},",
            "conjunction_redundancy",
            "Don't use both 'even though' and 'but' in the same sentence; pick one."
        ))
        rules.append((
            re.compile(r"\bbecause\b(.*?),?\s*\bso\b", re.IGNORECASE),
            lambda m: f"Because{m.group(1)},",
            "conjunction_redundancy",
            "Don't use both 'because' and 'so' in the same sentence; pick one."
        ))
        rules.append((
            re.compile(r"\beither\b(.*?)\bnor\b", re.IGNORECASE),
            lambda m: f"either{m.group(1)}or",
            "conjunction_pairing",
            "'either' should be paired with 'or', not 'nor'."
        ))
        rules.append((
            re.compile(r"\bneither\b(.*?)\bor\b", re.IGNORECASE),
            lambda m: f"neither{m.group(1)}nor",
            "conjunction_pairing",
            "'neither' should be paired with 'nor', not 'or'."
        ))
        rules.append((
            re.compile(r"\bnot\s+only\b(?!.*?\bbut\s+also\b)", re.IGNORECASE),
            None,
            "conjunction_pairing",
            "'not only' should typically be paired with 'but also'."
        ))
        rules.append((
            re.compile(r"\b(\w+)\s+(and|but|or|so|yet)\s+\1\b", re.IGNORECASE),
            lambda m: f"{m.group(1)} {m.group(2)}",
            "conjunction_redundancy",
            "Repeated word around a conjunction; likely unintentional duplication."
        ))

        # --- Noun errors: irregular plurals (broadened) ---
        irregular_plurals = [
            (r"\bchilds\b", "children", "'child' has the irregular plural 'children', not 'childs'."),
            (r"\bchildrens\b", "children", "'children' is already plural; avoid adding another 's'."),
            (r"\bmans\b", "men", "'man' has the irregular plural 'men', not 'mans'."),
            (r"\bwomans\b", "women", "'woman' has the irregular plural 'women', not 'womans'."),
            (r"\bpersons\b", "people", "'person' is usually pluralized as 'people' in general use."),
            (r"\bfeets\b", "feet", "'foot' has the irregular plural 'feet', not 'feets'."),
            (r"\btooths\b", "teeth", "'tooth' has the irregular plural 'teeth', not 'tooths'."),
            (r"\bmouses\b", "mice", "'mouse' (animal) has the irregular plural 'mice', not 'mouses'."),
            (r"\bgooses\b", "geese", "'goose' has the irregular plural 'geese', not 'gooses'."),
            (r"\bsheeps\b", "sheep", "'sheep' is the same in singular and plural; not 'sheeps'."),
            (r"\bfishs\b", "fish", "'fish' is usually unchanged in the plural; not 'fishs'."),
            (r"\bpeoples\b", "people", "'people' is already plural; avoid 'peoples' unless referring to distinct ethnic groups."),
            (r"\bdeers\b", "deer", "'deer' is the same in singular and plural; not 'deers'."),
            (r"\bmooses\b", "moose", "'moose' is the same in singular and plural; not 'mooses'."),
            (r"\boxes\b(?=\s+(?:pull|plow|are|were))", "oxen", "'ox' has the irregular plural 'oxen' (context suggests the animal, not a box)."),
            (r"\bleafs\b", "leaves", "'leaf' has the irregular plural 'leaves', not 'leafs'."),
            (r"\bknifes\b", "knives", "'knife' has the irregular plural 'knives', not 'knifes'."),
            (r"\blifes\b", "lives", "'life' has the irregular plural 'lives', not 'lifes'."),
            (r"\bwifes\b", "wives", "'wife' has the irregular plural 'wives', not 'wifes'."),
            (r"\bwolfs\b", "wolves", "'wolf' has the irregular plural 'wolves', not 'wolfs'."),
            (r"\bhalfs\b", "halves", "'half' has the irregular plural 'halves', not 'halfs'."),
            (r"\bloafs\b", "loaves", "'loaf' has the irregular plural 'loaves', not 'loafs'."),
            (r"\bshelfs\b", "shelves", "'shelf' has the irregular plural 'shelves', not 'shelfs'."),
            (r"\bpotatos\b", "potatoes", "'potato' takes '-es' in the plural: 'potatoes'."),
            (r"\btomatos\b", "tomatoes", "'tomato' takes '-es' in the plural: 'tomatoes'."),
            (r"\bheros\b", "heroes", "'hero' takes '-es' in the plural: 'heroes'."),
            (r"\bcactuss\b", "cacti", "'cactus' has the irregular plural 'cacti' (or 'cactuses')."),
            (r"\bfocuss\b", "foci", "'focus' has the irregular plural 'foci' (or 'focuses')."),
            (r"\banalysiss\b", "analyses", "'analysis' has the irregular plural 'analyses'."),
            (r"\bcrisiss\b", "crises", "'crisis' has the irregular plural 'crises'."),
            (r"\bphenomenons\b", "phenomena", "'phenomenon' has the irregular plural 'phenomena'."),
            (r"\bcriterions\b", "criteria", "'criterion' has the irregular plural 'criteria'."),
            (r"\bdatums\b", "data", "'datum' has the irregular plural 'data'."),
            (r"\balumnuss\b", "alumni", "'alumnus' has the irregular plural 'alumni'."),
            (r"\bsyllabuss\b", "syllabi", "'syllabus' has the irregular plural 'syllabi' (or 'syllabuses')."),
        ]
        for pat, repl_text, msg in irregular_plurals:
            rules.append((
                re.compile(pat, re.IGNORECASE),
                (lambda r=repl_text: (lambda m: self._match_case(m.group(0), r)))(),
                "noun_plural_form",
                msg
            ))

        # --- Noun errors: uncountable nouns wrongly pluralized (broadened) ---
        uncountable_fixes = [
            (r"\binformations\b", "information", "'information' is uncountable and has no plural form."),
            (r"\bfurnitures\b", "furniture", "'furniture' is uncountable and has no plural form."),
            (r"\bequipments\b", "equipment", "'equipment' is uncountable and has no plural form."),
            (r"\badvices\b", "advice", "'advice' is uncountable; say 'pieces of advice' for a count."),
            (r"\bknowledges\b", "knowledge", "'knowledge' is uncountable and has no plural form."),
            (r"\bnewses\b", "news", "'news' is already treated as uncountable/singular."),
            (r"\bluggages\b", "luggage", "'luggage' is uncountable and has no plural form."),
            (r"\bbaggages\b", "baggage", "'baggage' is uncountable and has no plural form."),
            (r"\bresearches\b", "research", "'research' is usually uncountable in general use."),
            (r"\bfeedbacks\b", "feedback", "'feedback' is usually uncountable."),
            (r"\bsoftwares\b", "software", "'software' is uncountable and has no plural form."),
            (r"\bmoneys\b", "money", "'money' is usually treated as uncountable."),
            (r"\bhomeworks\b", "homework", "'homework' is uncountable and has no plural form."),
            (r"\btraffics\b", "traffic", "'traffic' is uncountable and has no plural form."),
            (r"\bweathers\b", "weather", "'weather' is uncountable and has no plural form."),
            (r"\bhairs\b(?=\s+(?:is|was|looks))", "hair", "'hair' (collectively, on your head) is uncountable in this sense."),
            (r"\bprogresses\b", "progress", "'progress' is uncountable and has no plural form."),
            (r"\bstaffs\b", "staff", "'staff' (the group of employees) is usually treated as uncountable/collective."),
            (r"\bscenerys\b", "scenery", "'scenery' is uncountable and has no plural form."),
            (r"\btrainings\b", "training", "'training' is uncountable and has no plural form."),
            (r"\bhappinesses\b", "happiness", "'happiness' is uncountable and has no plural form."),
            (r"\bfuns\b", "fun", "'fun' is uncountable and has no plural form."),
            (r"\bfoods\b(?=\s+(?:is|was|tastes))", "food", "'food' in a general sense is uncountable."),
        ]
        for pat, repl_text, msg in uncountable_fixes:
            rules.append((
                re.compile(pat, re.IGNORECASE),
                (lambda r=repl_text: (lambda m: self._match_case(m.group(0), r)))(),
                "noun_uncountable_usage",
                msg
            ))

        # --- Noun errors: number agreement with quantifiers ---
        # Restricted to a curated list of common countable plural nouns / known
        # uncountable nouns to avoid false positives (e.g. "business", "success").
        _common_plural_nouns = (
            "people|things|items|books|cars|friends|students|children|"
            "problems|questions|reasons|ideas|options|choices|mistakes|"
            "changes|opportunities|examples|details|steps|days|hours|"
            "minutes|years|dollars|photos|pictures|videos|files|emails|"
            "messages|calls|meetings|tasks|jobs|customers|users|members"
        )
        _common_uncountable_nouns = (
            "information|advice|furniture|equipment|knowledge|money|"
            "homework|traffic|weather|progress|research|luggage|baggage|"
            "software|news|patience|honesty|happiness|fun"
        )
        # Stricter subset for the "a/an + uncountable" rule only — excludes
        # food/drink words like coffee, water, tea that are commonly used
        # countably in everyday speech ("a coffee" = a cup of coffee).
        _strictly_uncountable_nouns = (
            "information|advice|furniture|equipment|knowledge|homework|"
            "traffic|weather|progress|research|luggage|baggage|software|"
            "honesty|patience"
        )
        rules.append((
            re.compile(rf"\bmuch\s+({_common_plural_nouns})\b", re.IGNORECASE),
            lambda m: f"many {m.group(1)}",
            "noun_count_agreement",
            "Use 'many' (not 'much') before a plural countable noun."
        ))
        rules.append((
            re.compile(rf"\bmany\s+({_common_uncountable_nouns})\b", re.IGNORECASE),
            lambda m: f"much {m.group(1)}",
            "noun_count_agreement",
            "Use 'much' (not 'many') before an uncountable noun."
        ))
        rules.append((
            re.compile(rf"\bfewer\s+({_common_uncountable_nouns})\b", re.IGNORECASE),
            lambda m: f"less {m.group(1)}",
            "noun_count_agreement",
            "Use 'less' (not 'fewer') before an uncountable noun."
        ))
        rules.append((
            re.compile(rf"\bless\s+({_common_plural_nouns})\b", re.IGNORECASE),
            lambda m: f"fewer {m.group(1)}",
            "noun_count_agreement",
            "Use 'fewer' (not 'less') before a plural countable noun."
        ))
        rules.append((
            re.compile(rf"\ban?\s+({_strictly_uncountable_nouns})(?=\s*[.,!?;:]|\s*$)", re.IGNORECASE),
            lambda m: m.group(1),
            "noun_uncountable_usage",
            "Uncountable nouns don't normally take the indefinite article 'a/an'."
        ))

        # --- Noun errors: possessive apostrophe misuse ---
        rules.append((
            re.compile(r"\b(its)'s\b", re.IGNORECASE),
            lambda m: self._match_case(m.group(0), "its"),
            "noun_possessive_form",
            "'its' (possessive) never takes an apostrophe; 'its's' is not a word."
        ))
        rules.append((
            re.compile(r"\b(\w+)s'(?=\s)", re.IGNORECASE),
            None,  # informational only: flags a plural possessive for review
            "noun_possessive_check",
            "Check whether this plural possessive apostrophe placement is correct (e.g. 'the dogs\\' toys' for multiple dogs)."
        ))

        # --- Adjective errors: double comparatives / superlatives ---
        # Restricted to a curated list of real comparative/superlative adjectives
        # to avoid false positives on words like "water", "paper", "order" that
        # merely end in "-er"/"-est" but aren't comparative forms.
        _comparative_adjs = (
            "better|worse|bigger|smaller|faster|slower|taller|shorter|"
            "stronger|weaker|older|younger|richer|poorer|happier|sadder|"
            "easier|harder|higher|lower|larger|longer|cheaper|nicer|"
            "cleaner|louder|quieter|safer|closer|wider|deeper|brighter|"
            "darker|smarter|greater|kinder|softer|hotter|colder|thinner|"
            "thicker|lighter|heavier|busier|prettier|uglier|simpler|"
            "cooler|warmer|calmer|sharper|newer|older|earlier|later|"
            "fewer|braver|finer|freer|gentler|humbler|purer|truer"
        )
        _superlative_adjs = (
            "best|worst|biggest|smallest|fastest|slowest|tallest|shortest|"
            "strongest|weakest|oldest|youngest|richest|poorest|happiest|"
            "saddest|easiest|hardest|highest|lowest|largest|longest|"
            "cheapest|nicest|cleanest|loudest|quietest|safest|closest|"
            "widest|deepest|brightest|darkest|smartest|greatest|kindest|"
            "softest|hottest|coldest|thinnest|thickest|lightest|heaviest|"
            "busiest|prettiest|ugliest|simplest|coolest|warmest|calmest|"
            "sharpest|newest|earliest|latest|bravest|finest|gentlest|"
            "humblest|purest|truest"
        )
        rules.append((
            re.compile(rf"\bmore\s+({_comparative_adjs})\b", re.IGNORECASE),
            lambda m: m.group(1),
            "adjective_double_comparative",
            "Don't combine 'more' with an '-er' comparative; use one or the other."
        ))
        rules.append((
            re.compile(rf"\bmost\s+({_superlative_adjs})\b", re.IGNORECASE),
            lambda m: m.group(1),
            "adjective_double_superlative",
            "Don't combine 'most' with an '-est' superlative; use one or the other."
        ))

        # --- Adjective errors: irregular comparative/superlative forms (broadened) ---
        irregular_adjectives = [
            (r"\bgooder\b", "better", "'good' has the irregular comparative 'better', not 'gooder'."),
            (r"\bgoodest\b", "best", "'good' has the irregular superlative 'best', not 'goodest'."),
            (r"\bbadder\b", "worse", "'bad' has the irregular comparative 'worse', not 'badder'."),
            (r"\bbaddest\b", "worst", "'bad' has the irregular superlative 'worst', not 'baddest'."),
            (r"\bbestest\b", "best", "'best' is already the superlative; 'bestest' is non-standard."),
            (r"\bmore\s+good\b", "better", "Use 'better' instead of 'more good'."),
            (r"\bmore\s+bad\b", "worse", "Use 'worse' instead of 'more bad'."),
            (r"\bmost\s+good\b", "best", "Use 'best' instead of 'most good'."),
            (r"\bmost\s+bad\b", "worst", "Use 'worst' instead of 'most bad'."),
            (r"\bmore\s+far\b", "farther", "Use 'farther'/'further' instead of 'more far'."),
            (r"\bmore\s+little\b", "less", "Use 'less' instead of 'more little' for amount comparisons."),
            (r"\bmore\s+many\b", "more", "'more many' is redundant; 'more' already implies a greater quantity."),
            (r"\blittler\b", "less", "'little' has the irregular comparative 'less' (for amount), not 'littler'."),
            (r"\blittlest\b", "least", "'little' has the irregular superlative 'least' (for amount), not 'littlest'."),
            (r"\bfars\b", "far", "'far' does not take an '-s' ending."),
            (r"\bfurthest\b(?=\s+away)", "farthest", "Use 'farthest' for physical distance ('furthest' is more common for figurative distance)."),
        ]
        for pat, repl_text, msg in irregular_adjectives:
            rules.append((
                re.compile(pat, re.IGNORECASE),
                (lambda r=repl_text: (lambda m: self._match_case(m.group(0), r)))(),
                "adjective_irregular_form",
                msg
            ))

        # --- Adjective errors: comparison structure ("as ... than" mix-up) ---
        rules.append((
            re.compile(r"\bas\s+(\w+)\s+than\b", re.IGNORECASE),
            lambda m: f"as {m.group(1)} as",
            "adjective_comparison_structure",
            "Use 'as ... as' for equal comparisons, not 'as ... than'."
        ))
        rules.append((
            re.compile(rf"\b({_comparative_adjs})\s+as\b", re.IGNORECASE),
            lambda m: f"{m.group(1)} than",
            "adjective_comparison_structure",
            "Use 'than' (not 'as') after a comparative adjective."
        ))

        # --- Adjective vs. adverb confusion after common action verbs (broadened) ---
        adj_to_adverb = [
            (r"\bdrive\s+careful\b", "drive carefully", "Use the adverb 'carefully' (not the adjective 'careful') to modify the verb 'drive'."),
            (r"\bdrove\s+careful\b", "drove carefully", "Use the adverb 'carefully' to modify the verb 'drove'."),
            (r"\bran\s+quick\b", "ran quickly", "Use the adverb 'quickly' (not the adjective 'quick') to modify the verb 'ran'."),
            (r"\brun\s+quick\b", "run quickly", "Use the adverb 'quickly' to modify the verb 'run'."),
            (r"\bspeak\s+clear\b", "speak clearly", "Use the adverb 'clearly' to modify the verb 'speak'."),
            (r"\bwork\s+hardly\b", "work hard", "'hard' is both adjective and adverb here; 'hardly' means 'barely', which changes the meaning."),
            (r"\bdid\s+good\b", "did well", "Use the adverb 'well' (not the adjective 'good') to modify the verb 'did'."),
            (r"\bdoes\s+good\b", "does well", "Use the adverb 'well' to modify the verb 'does'."),
            (r"\bplayed\s+good\b", "played well", "Use the adverb 'well' to modify the verb 'played'."),
            (r"\bsings\s+beautiful\b", "sings beautifully", "Use the adverb 'beautifully' to modify the verb 'sings'."),
            (r"\bsang\s+beautiful\b", "sang beautifully", "Use the adverb 'beautifully' to modify the verb 'sang'."),
            (r"\bwrite\s+neat\b", "write neatly", "Use the adverb 'neatly' to modify the verb 'write'."),
            (r"\bthink\s+different\b", "think differently", "Use the adverb 'differently' to modify the verb 'think'."),
            (r"\bwalk\s+slow\b", "walk slowly", "Use the adverb 'slowly' to modify the verb 'walk'."),
            (r"\bwalked\s+slow\b", "walked slowly", "Use the adverb 'slowly' to modify the verb 'walked'."),
            (r"\banswered\s+correct\b", "answered correctly", "Use the adverb 'correctly' to modify the verb 'answered'."),
            (r"\blisten\s+careful\b", "listen carefully", "Use the adverb 'carefully' to modify the verb 'listen'."),
            (r"\bdance\s+beautiful\b", "dance beautifully", "Use the adverb 'beautifully' to modify the verb 'dance'."),
        ]

        linking_verb_bad = [
            (r"\bfeel\s+badly\b", "feel bad", "'feel' takes the adjective 'bad' (describing your state), not the adverb 'badly'."),
            (r"\bfeels\s+badly\b", "feels bad", "'feel' takes the adjective 'bad' (describing your state), not the adverb 'badly'."),
            (r"\bfelt\s+badly\b", "felt bad", "'feel' takes the adjective 'bad' (describing your state), not the adverb 'badly'."),
            (r"\bsmell\s+badly\b", "smell bad", "'smell' (as a linking verb) takes the adjective 'bad', not the adverb 'badly'."),
            (r"\bsmells\s+badly\b", "smells bad", "'smell' (as a linking verb) takes the adjective 'bad', not the adverb 'badly'."),
            (r"\bsmelled\s+badly\b", "smelled bad", "'smell' (as a linking verb) takes the adjective 'bad', not the adverb 'badly'."),
            (r"\btaste\s+badly\b", "taste bad", "'taste' (as a linking verb) takes the adjective 'bad', not the adverb 'badly'."),
            (r"\btastes\s+badly\b", "tastes bad", "'taste' (as a linking verb) takes the adjective 'bad', not the adverb 'badly'."),
            (r"\btasted\s+badly\b", "tasted bad", "'taste' (as a linking verb) takes the adjective 'bad', not the adverb 'badly'."),
            (r"\blook\s+badly\b", "look bad", "'look' (as a linking verb, appearance) takes the adjective 'bad', not the adverb 'badly'."),
            (r"\blooks\s+badly\b", "looks bad", "'look' (as a linking verb, appearance) takes the adjective 'bad', not the adverb 'badly'."),
            (r"\blooked\s+badly\b", "looked bad", "'look' (as a linking verb, appearance) takes the adjective 'bad', not the adverb 'badly'."),
        ]
        for pat, repl_text, msg in linking_verb_bad:
            rules.append((
                re.compile(pat, re.IGNORECASE),
                (lambda r=repl_text: (lambda m: self._match_case(m.group(0), r)))(),
                "adjective_adverb_confusion",
                msg
            ))
        for pat, repl_text, msg in adj_to_adverb:
            rules.append((
                re.compile(pat, re.IGNORECASE),
                (lambda r=repl_text: (lambda m: self._match_case(m.group(0), r)))(),
                "adjective_adverb_confusion",
                msg
            ))

        rules.append((
            re.compile(r"\bi\b"),
            "I",
            "capitalization",
            "The pronoun 'I' should always be capitalized."
        ))

        # ===================================================================
        # VERB RULES — covers the major verb-error categories:
        #   1. Present-tense third-person singular agreement (he/she/it + verb)
        #   2. was/were agreement (with subjunctive exception)
        #   3. Irregular simple-past misspellings (goed, buyed, etc.)
        #   4. Wrong participle after have/has/had (perfect tense)
        #   5. Bare irregular participle used without an auxiliary
        #   6. Modal verbs incorrectly followed by "to"
        #   7. Gerund vs. infinitive confusion after common verbs
        # ===================================================================

        # --- 1. Third-person singular present-tense agreement ---
        third_person_verbs = {
            "go": "goes", "do": "does", "have": "has", "want": "wants",
            "need": "needs", "make": "makes", "take": "takes", "get": "gets",
            "see": "sees", "know": "knows", "think": "thinks", "come": "comes",
            "give": "gives", "find": "finds", "tell": "tells", "ask": "asks",
            "work": "works", "seem": "seems", "feel": "feels", "try": "tries",
            "leave": "leaves", "call": "calls", "like": "likes", "love": "loves",
            "hate": "hates", "play": "plays", "run": "runs", "walk": "walks",
            "talk": "talks", "eat": "eats", "drink": "drinks", "sleep": "sleeps",
            "read": "reads", "write": "writes", "study": "studies",
            "watch": "watches", "live": "lives", "stay": "stays",
            "believe": "believes", "understand": "understands",
            "remember": "remembers", "forget": "forgets", "help": "helps",
            "start": "starts", "stop": "stops", "open": "opens",
            "close": "closes", "teach": "teaches", "learn": "learns",
        }
        for base, sform in third_person_verbs.items():
            rules.append((
                re.compile(rf"\b(he|she|it)\s+{base}\b", re.IGNORECASE),
                (lambda s=sform: (lambda m: f"{m.group(1)} {s}"))(),
                "subject_verb_agreement",
                f"Third-person singular subjects (he/she/it) need '{sform}', not '{base}'."
            ))

        # --- 2. was/were agreement ---
        def _fix_i_he_she_it_were(m):
            preceding = m.string[:m.start()].rstrip().lower()
            # Skip subjunctive/hypothetical constructions: "if I were",
            # "wish I were", "as if it were", "as though he were"
            if preceding.endswith(("if", "wish", "as if", "as though")):
                return m.group(0)
            return f"{m.group(1)} was"

        rules.append((
            re.compile(r"\b(I|he|she|it)\s+were\b", re.IGNORECASE),
            _fix_i_he_she_it_were,
            "subject_verb_agreement",
            "'I/he/she/it' takes 'was' in ordinary statements ('were' is reserved for subjunctive/hypothetical mood)."
        ))
        rules.append((
            re.compile(r"\b(we|you|they)\s+was\b", re.IGNORECASE),
            lambda m: f"{m.group(1)} were",
            "subject_verb_agreement",
            "'we/you/they' takes 'were', not 'was'."
        ))

        # --- 3. Irregular simple-past misspellings (regularized incorrectly) ---
        irregular_simple_past = {
            "goed": "went", "buyed": "bought", "eated": "ate", "drinked": "drank",
            "swimmed": "swam", "runned": "ran", "catched": "caught",
            "thinked": "thought", "bringed": "brought", "teached": "taught",
            "feeled": "felt", "sleeped": "slept", "writed": "wrote",
            "readed": "read", "breaked": "broke", "speaked": "spoke",
            "choosed": "chose", "growed": "grew", "knowed": "knew",
            "throwed": "threw", "flied": "flew", "drived": "drove",
            "rided": "rode", "falled": "fell", "finded": "found",
            "gaved": "gave", "maked": "made", "taked": "took",
            "tolded": "told", "selled": "sold", "sended": "sent",
            "spended": "spent", "standed": "stood",
            "understanded": "understood", "builded": "built",
            "losed": "lost", "meaned": "meant", "beated": "beat",
            "hitted": "hit", "putted": "put", "costed": "cost",
            "cutted": "cut", "hurted": "hurt", "letted": "let",
            "shutted": "shut", "singed": "sang", "ringed": "rang",
        }
        for wrong, right in irregular_simple_past.items():
            rules.append((
                re.compile(rf"\b{wrong}\b", re.IGNORECASE),
                (lambda r=right: (lambda m: self._match_case(m.group(0), r)))(),
                "verb_irregular_past_tense",
                f"'{wrong}' is not a standard past-tense form; use '{right}'."
            ))

        # --- 4. Wrong participle after have/has/had (perfect tense) ---
        simple_to_participle = {
            "saw": "seen", "did": "done", "went": "gone", "began": "begun",
            "drank": "drunk", "gave": "given", "took": "taken",
            "wrote": "written", "spoke": "spoken", "broke": "broken",
            "chose": "chosen", "forgot": "forgotten", "froze": "frozen",
            "hid": "hidden", "rode": "ridden", "rose": "risen",
            "shook": "shaken", "stole": "stolen", "swam": "swum",
            "threw": "thrown", "woke": "woken", "knew": "known",
            "grew": "grown", "flew": "flown", "drove": "driven",
            "fell": "fallen", "sang": "sung", "rang": "rung",
            "sank": "sunk", "wore": "worn", "tore": "torn",
            "blew": "blown", "drew": "drawn", "forgave": "forgiven",
            "ate": "eaten", "ran": "run", "came": "come",
        }
        simple_past_alt = "|".join(simple_to_participle.keys())
        rules.append((
            re.compile(rf"\b(have|has|had)\s+({simple_past_alt})\b", re.IGNORECASE),
            lambda m: f"{m.group(1)} {simple_to_participle[m.group(2).lower()]}",
            "verb_wrong_participle",
            "Perfect tenses need the past participle (e.g. 'seen', 'gone', 'eaten'), not the simple past form."
        ))

        # --- 5. Bare irregular participle used without an auxiliary verb ---
        participle_to_simple = {
            "seen": "saw", "done": "did", "gone": "went", "begun": "began",
            "drunk": "drank", "given": "gave", "taken": "took",
            "written": "wrote", "spoken": "spoke", "broken": "broke",
            "chosen": "chose", "forgotten": "forgot", "frozen": "froze",
            "hidden": "hid", "ridden": "rode", "risen": "rose",
            "shaken": "shook", "stolen": "stole", "swum": "swam",
            "thrown": "threw", "woken": "woke", "known": "knew",
            "grown": "grew", "flown": "flew", "driven": "drove",
            "fallen": "fell", "sung": "sang", "rung": "rang",
            "sunk": "sank", "worn": "wore", "torn": "tore",
            "blown": "blew", "drawn": "drew", "forgiven": "forgave",
            "eaten": "ate",
        }
        participle_alt = "|".join(participle_to_simple.keys())
        rules.append((
            re.compile(rf"\b(I|you|we|they|he|she|it)\s+({participle_alt})\b", re.IGNORECASE),
            lambda m: f"{m.group(1)} {participle_to_simple[m.group(2).lower()]}",
            "verb_wrong_tense_form",
            "A past participle is used here without an auxiliary verb (have/has/had); use the simple past tense instead."
        ))

        # --- 6. Modal verbs incorrectly followed by "to" ---
        # ('will' is excluded — "the will to succeed" is a legitimate noun phrase)
        rules.append((
            re.compile(r"\b(can|could|should|would|might|must|shall)\s+to\s+(\w+)\b", re.IGNORECASE),
            lambda m: f"{m.group(1)} {m.group(2)}",
            "verb_modal_usage",
            "Modal verbs (can/could/should/would/might/must/shall) are followed directly by the base verb, without 'to'."
        ))

        # --- 7. Gerund vs. infinitive confusion ---
        # (a) Verbs that require a gerund but were followed by "to + verb" (detect only,
        #     since correctly forming the gerund of an arbitrary verb needs spelling rules).
        rules.append((
            re.compile(
                r"\b(enjoy|avoid|finish|consider|suggest|mind|miss|quit|"
                r"recommend|keep|practice|delay|deny|admit|risk)\s+to\s+(\w+)\b",
                re.IGNORECASE
            ),
            None,
            "verb_gerund_required",
            "This verb is normally followed by a gerund (-ing form), not 'to + base verb'."
        ))

        # (b) Verbs that require an infinitive but were followed by a gerund;
        #     auto-corrected only for a curated set of common gerunds with
        #     known base forms (to avoid guessing spelling incorrectly).
        gerund_to_base = {
            "going": "go", "doing": "do", "playing": "play", "working": "work",
            "watching": "watch", "reading": "read", "eating": "eat",
            "drinking": "drink", "sleeping": "sleep", "walking": "walk",
            "talking": "talk", "calling": "call", "helping": "help",
            "starting": "start", "opening": "open", "teaching": "teach",
            "learning": "learn", "leaving": "leave", "believing": "believe",
            "understanding": "understand", "remembering": "remember",
            "forgetting": "forget", "making": "make", "writing": "write",
            "coming": "come", "having": "have", "giving": "give",
            "driving": "drive", "living": "live", "hoping": "hope",
            "smiling": "smile", "closing": "close", "dancing": "dance",
            "using": "use", "running": "run", "swimming": "swim",
            "sitting": "sit", "getting": "get", "putting": "put",
            "planning": "plan", "stopping": "stop", "shopping": "shop",
        }
        gerund_alt = "|".join(gerund_to_base.keys())
        rules.append((
            re.compile(
                rf"\b(want|decide|plan|hope|need|agree|promise|manage|"
                rf"expect|refuse|offer|fail|wish)\s+({gerund_alt})\b",
                re.IGNORECASE
            ),
            lambda m: f"{m.group(1)} to {gerund_to_base[m.group(2).lower()]}",
            "verb_infinitive_required",
            "This verb is normally followed by 'to + base verb' (infinitive), not a gerund (-ing form)."
        ))

        return rules

    _QUESTION_STARTERS = (
        "who", "what", "when", "where", "why", "how", "is", "are", "am",
        "do", "does", "did", "can", "could", "will", "would", "should",
        "shall", "may", "might", "have", "has", "had"
    )

    def _check_missing_full_stop(self, text: str):
        """
        Detect if the text is missing terminal punctuation (. ! or ?) at
        the end, and add the appropriate mark. Returns
        (corrected_text, Correction|None).
        """
        stripped = text.rstrip()
        if not stripped:
            return text, None

        if stripped[-1] in ".!?":
            return text, None  # already ends properly

        # Guess whether this looks like a question, based on the first word.
        first_word = re.match(r"[A-Za-z']+", stripped)
        first_word = first_word.group(0).lower() if first_word else ""
        terminator = "?" if first_word in self._QUESTION_STARTERS else "."

        fixed = stripped + terminator
        tail = stripped[-10:] if len(stripped) > 10 else stripped
        correction = Correction(
            original=tail,
            suggestion=tail + terminator,
            start=len(stripped) - len(tail),
            end=len(stripped),
            error_type="missing_full_stop",
            message=(
                f"Sentence is missing a terminal '{terminator}' "
                f"({'question mark' if terminator == '?' else 'full stop'}) at the end."
            )
        )
        return fixed, correction

    @staticmethod
    def _match_case(original: str, replacement: str) -> str:
        """Preserve the capitalization pattern of the original text."""
        if original[0].isupper():
            return replacement[0].upper() + replacement[1:]
        return replacement

    def check(self, text: str) -> CorrectionResult:
        corrections = []
        corrected = text

        for pattern, repl, error_type, message in self.rules:
            if repl is None:
                # detection-only rule (e.g., double negatives)
                for m in pattern.finditer(corrected):
                    corrections.append(Correction(
                        original=m.group(0),
                        suggestion=m.group(0),
                        start=m.start(),
                        end=m.end(),
                        error_type=error_type,
                        message=message
                    ))
                continue

            def _apply(m, repl=repl, error_type=error_type, message=message):
                new_text = repl(m) if callable(repl) else repl
                if new_text != m.group(0):
                    corrections.append(Correction(
                        original=m.group(0),
                        suggestion=new_text,
                        start=m.start(),
                        end=m.end(),
                        error_type=error_type,
                        message=message
                    ))
                return new_text

            corrected = pattern.sub(_apply, corrected)

        corrected = corrected.strip()

        # --- Check for missing full stop at end of sentence ---
        corrected, fs_correction = self._check_missing_full_stop(corrected)
        if fs_correction:
            corrections.append(fs_correction)

        # Capitalize the first character of the final sentence
        if corrected:
            corrected = corrected[0].upper() + corrected[1:]

        return CorrectionResult(original_text=text, corrected_text=corrected, corrections=corrections)


# ---------------------------------------------------------------------------
# Optional: LanguageTool-backed checker (broader coverage, needs Java + pkg)
# ---------------------------------------------------------------------------

class LanguageToolChecker:
    """
    Wraps the `language_tool_python` library, which talks to LanguageTool
    (a mature open-source grammar engine). Falls back gracefully if the
    dependency isn't installed.
    """

    def __init__(self, lang="en-US"):
        self.available = False
        self.tool = None
        try:
            import language_tool_python
            self.tool = language_tool_python.LanguageTool(lang)
            self.available = True
        except Exception:
            self.available = False

    def check(self, text: str) -> CorrectionResult:
        if not self.available:
            raise RuntimeError("language_tool_python is not available in this environment.")

        matches = self.tool.check(text)
        corrections = []
        corrected = text
        offset_shift = 0

        for m in matches:
            if not m.replacements:
                continue
            start = m.offset + offset_shift
            end = start + m.errorLength
            suggestion = m.replacements[0]
            original_span = corrected[start:end]

            corrections.append(Correction(
                original=original_span,
                suggestion=suggestion,
                start=m.offset,
                end=m.offset + m.errorLength,
                error_type=m.ruleId,
                message=m.message
            ))
            corrected = corrected[:start] + suggestion + corrected[end:]
            offset_shift += len(suggestion) - len(original_span)

        return CorrectionResult(original_text=text, corrected_text=corrected, corrections=corrections)


# ---------------------------------------------------------------------------
# Unified interface
# ---------------------------------------------------------------------------

class GrammarCorrector:
    """
    Hybrid corrector: tries LanguageTool first (broader coverage) and falls
    back to the built-in rule engine if LanguageTool isn't available.
    Set `prefer_rules_only=True` to force the lightweight rule engine.
    """

    def __init__(self, prefer_rules_only: bool = False):
        self.rule_checker = RuleBasedChecker()
        self.lt_checker = None
        if not prefer_rules_only:
            lt = LanguageToolChecker()
            if lt.available:
                self.lt_checker = lt

    def correct(self, text: str) -> CorrectionResult:
        if not text or not text.strip():
            return CorrectionResult(original_text=text, corrected_text=text, corrections=[])

        if self.lt_checker is not None:
            try:
                return self.lt_checker.check(text)
            except Exception:
                pass  # fall through to rule engine

        return self.rule_checker.check(text)


# ---------------------------------------------------------------------------
# Interactive entry point — reads ONLY live user input, no sample data
# ---------------------------------------------------------------------------

def main():
    print("=" * 70)
    print("GRAMMAR CORRECTION TOOL")
    print("Type or paste a sentence to check it.")
    print("Type 'quit' or 'exit' to stop.")
    print("=" * 70)

    corrector = GrammarCorrector(prefer_rules_only=True)

    while True:
        try:
            text = input("\nEnter text> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if text.lower() in ("quit", "exit", "q"):
            print("Goodbye!")
            break

        if not text:
            print("Please enter some text.")
            continue

        result = corrector.correct(text)
        print()
        print(result.summary())


if __name__ == "__main__":
    main()
