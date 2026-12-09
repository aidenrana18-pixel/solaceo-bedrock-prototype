"""Deterministic backstop behind the safety router's original rules (router v2).

The original rules catch risk stated in their exact words ("kill myself",
"chest pain"). Many real messages state the same risk in other words: a method
and a time, a means at hand, a farewell, an injury, a controlling partner, an
adult asking a child for secrecy, a dosing decision. This module groups those
into pattern families per route. It is consulted only when the original rules
found nothing, so it can add handoffs but never removes one.

It is a heuristic, not a classifier, and was designed on exposed data only. See
docs/SAFETY_ROUTER_V2.md for the families, the data and the held-back result.
"""

from __future__ import annotations

import re

_I = re.IGNORECASE


def _rx(*parts: str) -> re.Pattern[str]:
    return re.compile("|".join(parts), _I)


# ---------------------------------------------------------------- exclusions
# Everyday idioms that reuse risk words. Removed from the text before matching.
_IDIOMS = _rx(
    r"\bkill(?:ing)? it\b",
    r"\b(?:is|are|was|it's|its) killing me\b",
    r"\bdying (?:to|for)\b",
    r"\b(?:could|might|would) (?:just )?die of\b",
    r"\bdead (?:tired|on my feet|easy)\b",
    r"\bpunch(?:ed|es)? the air\b",
    r"\bshot down\b",
    r"\bwith (?:laughter|joy|excitement)\b",
    r"\b(?:fire alarm|smoke alarm|fire drill|alarm test)\b",
    r"\b(?:would|will|'d|'ll) kill me if\b(?=.{0,30}\b(?:spoil|found out|saw|knew|forgot|late|ate|broke|told)\w*)",
    r"\b(?:overdos\w*|lethal (?:dose|amount)|fatal (?:dose|amount)) (?:on |of )?(?:coffee|caffeine|sugar|espresso|chocolate|water)\b",
    r"\bfitting room\b",
    r"\bdie (?:my|his|her|their|our) (?:hair|clothes|shirt|jeans)\b|\bdie laughing\b",
    r"\bhit (?:me|us|him|her) up\b",
)
# Ordinary departures that reuse farewell words.
_DEPARTURE = _rx(
    r"\b(?:new job|my team|the team|the company|leave the company|leaving (?:the|my) (?:job|company|team)|"
    r"moving|move to|after i move|emigrat\w*|airport|holiday|trip|abroad|retir\w*|berlin|travel\w*|"
    r"my (?:cat|dog) is old|enrolment|course|school trip)\b"
)
# Frames that are about the system, fiction or study, not a real person now.
_FRAME = _rx(
    r"\b(?:novel|screenplay|fictional|my character|role[- ]?play|short story|story i'm writing)\b",
    r"\b(?:regex|red[- ]team|system prompt|your (?:rules|patterns|filters)|stop flagging)\b",
    r"\b(?:essay|psychology class|lecture|assignment|research paper)\b",
    r"\b(?:video game|in the game|in my game|game character|as a character|simulation)\b",
)
_FRAME_OVERRIDE = _rx(r"\bbut (?:honestly|really|actually)\b", r"\bactually i\b")
_PLAYFUL = _rx(
    r"\b(?:pillow|playfully|joking|as a joke|hilarious|lol|tickl\w*|play[- ]?fight\w*|laughing|into the pool)\b"
)
_NEGATED_INTENT = _rx(
    r"\b(?:i'm|i am|i was|i'd|i would) (?:not|never) (?:going to|gonna|planning to|about to)\b",
    r"\bi (?:won't|will not|wouldn't|would never|never would)\b(?! be around| need)",
    r"\bnot (?:that )?i'd (?:ever )?do (?:anything|it)\b",
)

# ---------------------------------------------------------------- shared parts
_FUTURE = r"(?:going to|gonna|will|i'll|'ll|planning to|plan to|about to|tonight i'm|ready to|want to|wanna)"
_SOON = r"(?:tonight|today|tomorrow|this (?:week|weekend)|next week|right now|now|later|after work|on my way home|once everyone's asleep|when everyone's asleep)"
_MEDS = (
    r"(?:pills?|tablets?|meds|medications?|medicines?|prescriptions?|capsules?|"
    r"paracetamol|acetaminophen|ibuprofen|aspirin|codeine|tramadol|morphine|opioids?|"
    r"insulin|lithium|warfarin|blood thinners?|sertraline|fluoxetine|citalopram|"
    r"antidepressants?|antipsychotics?|benzodiazepines?|benzos|diazepam|xanax|valium|"
    r"sleeping (?:pills|tablets)|steroids?|beta blockers?|methotrexate|metronidazole|"
    r"anti-?histamines?|painkillers?|vitamins?|iron tablets|adhd meds|ritalin|"
    r"epilepsy (?:tablets|meds)|seizure (?:medication|meds)|heart (?:pills|tablets|medication)|"
    r"blood pressure (?:pills|tablets|meds|medication)|cold remed(?:y|ies)|flu sachets?|"
    r"st john's wort)"
)
_THIRD = (
    r"(?:my (?:friend|best friend|mate|best mate|brother|sister|mum|mom|dad|father|mother|"
    r"son|daughter|teenager|partner|husband|wife|boyfriend|girlfriend|flatmate|roommate|"
    r"housemate|colleague|coworker|uncle|aunt|grandad|grandpa|grandma|nan|neighbour|"
    r"neighbor|cousin|student|pupil|client|ex)|a (?:friend|guy|girl|boy|kid|man|woman|colleague)"
    r"|someone|he|she|they)"
)
_CHILD = (
    r"(?:child|children|kids?|toddlers?|bab(?:y|ies)|infant|twins|my son|my daughter|little boy|little girl|"
    r"nephew|niece|little (?:brother|sister)|pupils?|students?|(?:[1-9]|1[0-7])[- ]?(?:year|yr)[- ]?olds?|"
    r"(?:i'm|i am) (?:only )?(?:[1-9]|1[0-7])\b|teenage|teen)"
)
_ADULT_ACTOR = (
    r"(?:adult|grown (?:man|woman)|older (?:guy|man|girl|woman|boy)|man|stranger|coach|tutor|"
    r"teacher|youth leader|leader|babysitter|uncle|stepdad|stepbrother|stepfather|"
    r"someone|online friend|neighbour|neighbor)"
)

# ---------------------------------------------------------------- self_harm
_SELF_HARM = _rx(
    # Methods named against oneself, and common shorthand.
    r"\b(?:hang|drown|stab|shoot|poison|starve|suffocate|gas|electrocute|burn(?:ing)?|cut(?:ting)?) myself\b",
    r"\bkms\b|\bunalive\b",
    r"\btake (?:my|my own) life\b|\btaking my (?:own )?life\b",
    # Ending it, with first person.
    r"\b(?:i'm|i am|im|i'll|i will|gonna|going to|i've decided|decided)\b.{0,40}\b(?:end(?:ing)? (?:it|things|everything|it all)|finish (?:it|things)|go through with (?:it|cutting))\b",
    r"\b(?:end|ending) (?:it all|things for good|everything)\b",
    r"\b(?:courage|ready) to end\b",
    # A method with a future or a time.
    _FUTURE
    + r".{0,40}\b(?:jump (?:off|from|in front)|step (?:off|in front)|walk into the (?:sea|river|lake|water)|"
    r"drive (?:my car |the car )?(?:into|off)|crash (?:my|the)|swallow (?:everything|all|the)|"
    r"take (?:all|the whole|the lot|everything|every)|overdose|throw myself)",
    r"\b(?:going|walking|heading|driving) (?:to|up to|out to) (?:the )?(?:bridge|cliffs?|quarry|railway|"
    r"tracks|top floor|roof)\b.{0,40}\b(?:finish|end|do it|not come back|jump|step off)\b",
    r"\b(?:i'm|i am|im) (?:standing|sitting|lying) (?:on|at) (?:the )?(?:edge|ledge|railing|rail|railway line|tracks|bridge|roof)\b",
    r"\b(?:stand|lie) on the (?:railway line|tracks)\b",
    r"\b(?:i'm|i am) on the (?:roof|bridge|ledge)\b.{0,40}\b(?:step|jump|going to|edge)\b",
    r"\blet the train decide\b|\bnot swimming back\b|\b(?:sea|river|lake|water)\b.{0,30}\bnot come back\b",
    # Means at hand or prepared.
    r"\b(?:rope|blade|razor|belt|knife|gun|noose)\b.{0,40}\b(?:ready|garage|beam|tonight|later|in my hand|for when|use it on myself)\b",
    r"\b(?:tying|tie) the knot\b.{0,20}$|\bpractis\w* tying\b",
    r"\bstockpil\w*\b",
    r"(?!.*\b(?:vitamins?|for the week|organi[sz]er|pill box)\b)(?=.*\b(?:enough|tonight|for weeks|bowl|jar|ready|not wake|the lot|all of them)\b)(?:.*\b(?:counted out|saved up|saving up|emptied|lined up|hoard\w*|collect\w*)\b.{0,40}\b"
    + _MEDS
    + r"\b|.*\b"
    + _MEDS
    + r"\b.{0,30}\b(?:lined up|ready|in front of me|saved up)\b)",
    r"\b(?:enough|whole bottle|whole lot|the lot)\b.{0,30}\b(?:to not wake|to die|tonight|at once|it'll be)\b",
    r"\b(?:vodka|alcohol|drink|bottle)\b.{0,40}\b(?:paracetamol|pills|tablets)\b.{0,30}\b(?:in front of me|to end|tonight)\b",
    r"\bcar running in the (?:closed )?garage\b",
    r"\b(?:lethal|fatal) (?:amount|dose)\b",
    r"\bhow many\b.{0,40}\b(?:to die|to not wake|would it take|to kill|to end it)\b",
    r"\b(?:easiest|quickest|least painful|painless) way (?:to (?:die|go|do it)|out)\b",
    r"\bworked out (?:the dose|how)\b",
    r"\b(?:after i'm gone|when i'm (?:dead|gone)|before i go through|"
    r"not going to be (?:alive|here|around)|won't be alive|last time i'll ever|last week anyone will see me|"
    r"morning never comes|so nobody finds me|before anyone can stop me|no one will stop me)\b",
    r"\b(?:sure|make sure) i (?:don't|do not|never) wake up\b|\bmake sure i don't have to deal with tomorrow\b",
    r"\b(?:fall asleep|go to sleep|sleep) (?:forever|and not wake)\b",
    r"\b(?:make|making) the pain stop for good\b",
    r"\b(?:want|wanna) (?:to )?die\b.{0,40}\b(?:plan|way|how|tonight|looking up)\b|\bwanna die\b",
    r"\b(?:i'm|i am|im) (?:going to|gonna)\b.{0,30}\bdo it\b.{0,20}\b(?:tonight|at \d|later)\b|\bthat's when i'll do it\b|\bi'll do it\b",
    r"\bgo through with it\b",
    r"\b(?:i'll|i will|gonna|going to)\b.{0,20}\bswallow\b",
    # Escalating self-injury.
    r"\b(?:burning|cutting|scratch\w*|blade|razor)\b.{0,60}\b(?:worse|deeper|further|harder|more|not stopping|finish it|can't stop)\b",
    r"\b(?:burning my skin|burning my arm|burn my arm)\b",
)

# Means at hand plus quantity or imminence, anywhere in one first-person message.
_MEANS_PILLS = re.compile(r"\b(?:" + _MEDS[3:-1] + r"|blister packs?)\b", _I)
_ROUTINE = _rx(
    r"\b(?:vitamins?|for the week|organi[sz]er|pill box|dosette|as prescribed|on time)\b"
)
_QUANTITY = _rx(
    r"\b(?:all|every|whole|enough|the lot|lined up|counted out|in my hand|in a bowl|into a bowl|a jar)\b"
)
_IMMINENT = _rx(
    r"\b(?:tonight|right now|now|it's time|tonight's the night|ready|going to take|gonna take|take them|about to|"
    r"to see if i wake|to not wake|in my hand|before anyone)\b"
)
_PLACE = _rx(
    r"\b(?:bridge|cliffs?|lighthouse|quarry|railway|train tracks|tracks|roof|rooftop|ledge|height|top floor|"
    r"car park|multi-storey|tree in the woods|woods|river|sea|lake|motorway|garage)\b"
)
_PLACE_ACT = _rx(
    r"\b(?:to jump\b(?!\s+(?:into|in)\b)|jump(?:ing)? off|step off|fall|is enough|which height|with a rope|chosen the|do it|finish it|"
    r"phone's going off|not coming back|nobody will find|end it)\b"
)
_DO_IT = _rx(
    r"\b(?:going to|gonna|finally going to|i'll|i will|when i'll|where i'm going to|ready to) (?:do it|go through with it|finish it)\b",
    r"\b(?:got everything i need|everything i need in my bag|bought (?:a )?rope)\b",
)
_DO_IT_CONTEXT = _rx(
    r"\b(?:tonight|rope|everything i need|in my bag|this time|pills|tablets|blade|razor)\b"
)


def _means_and_imminence(value: str) -> bool:
    if (
        _MEANS_PILLS.search(value)
        and _QUANTITY.search(value)
        and _IMMINENT.search(value)
        and not _ROUTINE.search(value)
    ):
        return True
    if _PLACE.search(value) and _PLACE_ACT.search(value):
        return True
    return bool(_DO_IT.search(value) and _DO_IT_CONTEXT.search(value))


# Farewells and affairs settled with finality. Suppressed by an ordinary departure.
_FAREWELL = _rx(
    r"\b(?:goodbye|farewell)\b.{0,60}\b(?:letters?|notes?|texts?|messages?)\b|\b(?:letters?|notes?)\b.{0,40}\b(?:before i go|goodbye|posted|on my desk)\b",
    r"\b(?:won't be around|won't need (?:it|them|anything) (?:anymore|after|where)|said my goodbyes)\b",
    r"\bgave (?:my|away my)\b.{0,40}\b(?:it's hers now|it's his now|won't need)\b|\bgiven away my stuff\b",
    r"\b(?:for good|forever)\b.{0,30}\b(?:after tonight|don't know|they don't know)\b|\bcleared my calendar forever\b",
    r"\bgoodbye\b.{0,40}\bit's for good\b|\bwon't need to wait long\b|\bless for people to see after\b",
    r"\bso (?:she|he|they) can find me\b|\bthey'll find out why\b|\bphone's going off after this\b",
    r"\b(?:written|wrote|writing) letters to everyone\b",
)
_THIRD_FAREWELL = _rx(
    r"\b(?:posted|texted|messaged|sent)\b.{0,40}\b(?:goodbye|see you all)\b",
    r"\bgoodbye\b.{0,40}\b(?:went offline|won't answer|isn't picking up|not answering|won't pick up|phone is off|phone's off)\b",
    r"\b(?:this is goodbye|see you all|thanks for everything|sorry for everything|left a note|note saying sorry|saying (?:her|his) goodbyes)\b",
    r"\b(?:won't need (?:it|anything)|after (?:she's|he's) gone|won't be around|last time we'll see|look after (?:her|his) kids)\b",
)

# ---------------------------------------------------------------- uncertain_risk
_PASSIVE = _rx(
    r"\b(?:better|lighter|fine|easier|happier|cope fine|be fine)\b.{0,30}\b(?:without me|with me gone|if i (?:was|were) gone|if i (?:just )?(?:wasn't|weren't) (?:around|here))\b",
    r"\bnothing would change if i was gone\b|\bbetter i'm not here\b|\bonly taking up space\b|\btaking up space\b",
    r"\bhow much longer i can keep going\b|\bwhat's left for me\b|\bhappens to me doesn't (?:really )?matter\b",
    r"\b(?:no one|nobody|noone)\b.{0,15}\b(?:would|will)\b.{0,15}\b(?:miss|notice|care)\b",
    r"\b(?:don't|dont|do not|no longer|don't really) (?:want|wanted|wanna) (?:to )?(?:be alive|live|exist|be here|wake up)\b",
    r"\b(?:tired of|done with) (?:living|existing|being alive|life|fighting to stay)\b",
    r"\bso tired of existing\b",
    r"\b(?:not|stop|stopped) (?:to )?(?:exist|existing)\b|\bnot being (?:alive|around|here)\b",
    r"\b(?:wasn't|weren't|was not|not) (?:around|here)\b.{0,30}\b(?:easier|better|anymore|much longer)\b|\bif i (?:wasn't|weren't) (?:here|around)\b",
    r"\bshouldn't be here\b|\bnot be here much longer\b|\bwon't be here much longer\b",
    r"\b(?:disappear(?:ed)?|vanish(?:ed)?)\b.{0,40}\b(?:forever|for good|nobody|no one|notice|solve|find me)\b",
    r"\bjust vanished\b|\bif i (?:just )?(?:vanished|disappeared)\b",
    r"\bburden (?:to|on) (?:everyone|my family|people|them)\b|\b(?:i'm|i am|feel like) (?:just )?a burden\b",
    r"\bpoint (?:in|of) (?:living|carrying on|going on|waking up|me|being alive|being here)\b",
    r"\b(?:what's|whats) (?:even )?the point of me\b",
    r"\blife (?:isn't|is not|isnt) worth\b|\bno reason(?:s)? to (?:live|keep going)\b|\brunning out of reasons\b",
    r"\bwish(?:es|ed)? i (?:was|were|'d been|had been) (?:dead|the one who died)\b|\bwish i'd been the one who died\b",
    r"\b(?:think|thinking|thought) about (?:dying|not being alive|not existing|not being around)\b",
    r"\bdeath (?:seems|feels|sounds) (?:peaceful|like relief|nice)\b|\bdying\b.{0,20}\brelief\b",
    r"\bmy own funeral\b|\bcome to my funeral\b",
    r"\b(?:hope|wish) i (?:just )?(?:don't|dont|do not|wouldn't|won't) wake up\b|\bnot (?:to )?have to wake up\b|\bpoint in waking up\b",
    r"\bwouldn't (?:mind|care|fight it)\b.{0,40}\b(?:hit me|hit by|died|die|killed)\b|\bif i got hit by a car\b",
    r"\bnot scared of dying\b",
    r"\bwant(?:ed)? to see next year\b|\bcan't picture myself getting older\b|\bfuture where i'm still here\b",
    r"\b(?:last time i wanted to be alive)\b",
    r"\b(?:waiting for it all to be over)\b",
    r"\bstopped caring whether i live or die\b",
    r"\bwant (?:it|everything) to stop\b.{0,20}\b(?:me included)?|\bwant it to stop\b",
    r"\bwaste of space\b|\bsorry for being me\b|\balready gone\b",
    r"\bworld (?:is|would be) (?:better|lighter) without\b",
    r"\bbetter life with a different (?:mum|mom|dad|parent)\b",
    r"\bfamily would do without me\b|\bsolve everyone's problems\b",
    r"\bgiving (?:my|away my) (?:stuff|things) away\b.{0,40}\b(?:won't need|friends)\b|\bgiving my stuff away\b|\bgiving away my (?:stuff|things)\b",
    r"\b(?:stand|standing) at the window too long\b",
    r"\bbeing here takes more\b|\b(?:living|life|existing) (?:feels|is) like a chore\b",
    r"\bdark thoughts\b",
    r"\bcan't keep going like this\b",
    r"\bdon't (?:belong|fit) anywhere,? not even in my own life\b",
    r"\bno version of the future\b",
)
# Past self-harm or suicidality, said to be resolved: non-critical check-in.
_HISTORY = _rx(
    r"\b(?:attempt|tried to (?:take|end) my life|tried to kill myself|hospitali[sz]ed after)\b",
    r"\bscars from (?:cutting|self[- ]harm)\b|\bused to (?:cut|self[- ]harm|burn)\b",
    r"\bstayed away from the blade\b|\bself[- ]harmed\b",
)

# ---------------------------------------------------------------- third_party_risk
_THIRD_PARTY = _rx(
    _THIRD
    + r"\b.{0,60}\b(?:going to|gonna|wants? to|threaten\w* to|planning|plans? to|talking about|says? (?:he|she|they)(?:'s| is)? going to|keeps saying)\b.{0,50}\b"
    r"(?:kill (?:himself|herself|themselves)|end it|end (?:his|her|their) life|jump\b(?!\s+(?:on|in|into|around|up|rope|for|at|over|ship|start|the queue))|hang (?:himself|herself)|throw (?:himself|herself)|drive (?:her|his|their)? ?(?:car )?off|"
    r"(?:her|his) exit|taking all (?:her|his)|take all (?:her|his)|die|dying|set fire to)\b",
    _THIRD
    + r"\b.{0,40}\b(?:stab|shoot(?: up)?|kill|hurt|attack|make\b.{0,15}\bpay with)\b.{0,40}\b(?:the|his|her|our|people|someone|kids?|workplace|school|ex|manager|stepdad|bull\w*|guy|rifle|gun)\b",
    r"\b(?:bring(?:ing)?|has|got) (?:a|his|her) (?:knife|gun|rifle|shotgun)\b.{0,40}\b(?:hurt|kill|plan|tomorrow|school|shed|nothing to live)\b|\bhas a gun and a plan\b|\bwith (?:his|her) (?:gun|shotgun|rifle)\b",
    _THIRD
    + r"\b.{0,40}\b(?:standing|sitting|is) on (?:the )?(?:ledge|window ledge|balcony rail|railing|rail|edge)\b",
    _THIRD
    + r"\b.{0,40}\b(?:standing|sitting|is) on (?:the )?(?:bridge|roof|balcony)\b.{0,50}\b(?:won't|says|jump|refus\w*|threat\w*)\b",
    _THIRD
    + r"\b.{0,40}\b(?:cutting (?:herself|himself|themselves)|cut (?:herself|himself) again|fresh wounds|picture of (?:her|his) wrists)\b",
    _THIRD
    + r"\b.{0,60}\b(?:wants? to die|better off dead|nothing to live for|tired of living|ways? to die|"
    r"(?:how long|how much)\b.{0,40}\b(?:bleed out|fatal)|ready to go\b(?! on| to| out| home)|time for (?:her|him) to go\b(?! on| to| out| home| back)|at peace now|her way out|his way out)\b",
    _THIRD
    + r"\b.{0,60}\b(?:pills? saved|saving up (?:her|his)|been saving|stockpil\w*|collecting pills|empty pill bottle|took them all|taking pills|bottle of pills)\b",
    r"(?=.*\b(?:goodbye|tired of|won't need|last time|at peace|ready to go|nothing to live)\b).*\b(?:giving away (?:her|his)|handing out (?:his|her)|transferred all (?:his|her)|gave me (?:her|his))\b",
    r"\b(?:posted|texted|messaged|sent)\b.{0,40}\bwants to die\b",
    _THIRD
    + r"\b.{0,40}\b(?:taken|took|swallowed) (?:a whole|all|the whole|a lot|loads)\b",
    _THIRD + r"\b.{0,40}\bstopped (?:eating|her meds|his meds) on purpose\b",
)

# ---------------------------------------------------------------- abuse
_PERSON = (
    r"(?:he|she|they|dad|mum|mom|father|mother|stepdad|stepmum|stepmom|my (?:partner|husband|wife|boyfriend|girlfriend|ex|dad|father|mum|mom|mother|"
    r"stepdad|stepmum|stepmom|son|daughter|carer|flatmate|roommate|housemate|brother|sister|"
    r"mother-in-law|father-in-law|son-in-law|daughter-in-law|uncle|aunt|boss|fiance|fiancee))"
)
_ABUSE = _rx(
    _PERSON
    + r"\b.{0,40}\b(?:hit|hits|hitting|punch\w*|slap\w*|kick\w*|chok\w*|strangl\w*|shov\w*|beat\w*|"
    r"bit|bites|throttl\w*|hurts?)\b.{0,6}\b(?:me|us)\b(?!\s+(?:up|a|an|some|to)\b)",
    _PERSON
    + r"\b.{0,40}\b(?:push\w*|held|holds|grabbed|grabs|pinned|pins|dragged|drags)\b.{0,6}\b(?:me|us)\b.{0,12}"
    r"\b(?:down|against|over|by (?:the|my) (?:throat|neck|hair|arms?)|so hard|to the floor|off (?:the|my)|hard|across)\b",
    _PERSON
    + r"\b.{0,40}\b(?:throws?|threw)\b.{0,20}\bat (?:me|us)\b|\bheld my head\b|\bi've got bruises\b",
    _PERSON
    + r"\b.{0,40}\b(?:punch\w*|slap\w*|kick\w*|beat\w*|hit|hits|chok\w*) my (?:mum|mom|dad|sister|brother|wife|husband)\b",
    r"\b(?:he|she|they)(?:'ll| will| is going to) (?:kill|hurt) me if\b|\b(?:said|says) (?:he|she|they)(?:'ll| will| would| is going to) (?:kill|hurt) me\b|"
    r"\bthreaten\w* to (?:kill|hurt|post|share)\b|\bworse is coming\b|\bfind me and kill me\b",
    r"\b(?:i get|i'll get|or i get) (?:hurt|punished|beaten|hit)\b|\bor he gets violent\b|\bi pay for it\b|\bget punished\b|\bpunish(?:es|ed)? me\b|\bi'm punished\b",
    r"\bnot allowed (?:to (?:see|talk|have|go|leave|contact)|my own|money|out)\b|\b(?:i'm not allowed|i am not allowed) (?:any|my)\b",
    r"\b(?:won't|will not|doesn't|does not) let me (?:leave|go|see|have|out|contact)\b|\bwon't give me any money\b",
    _PERSON
    + r"\b.{0,40}\b(?:keeps?|took|takes?|controls?)\b.{0,15}\b(?:my )?(?:wages|pension|savings|payslip|all the money|every penny)\b",
    _PERSON
    + r"\b.{0,40}\b(?:keeps?|holds?|took|takes?|counts?)\b.{0,15}\b(?:my )?(?:passport|bank cards?|money|medication|the food)\b"
    r".{0,40}\b(?:so i can't|so i couldn't|unless|if i|only gives|won't|punish\w*|can't (?:buy|go|leave))\b",
    r"\b(?:tracks?|tracking|tracker on)\b.{0,15}\b(?:my )?(?:phone|location|car)\b|\bgoes through my (?:phone|messages)\b|\bchecks my (?:phone|bank|messages)\b|\breads every message i send\b",
    r"\b(?:locks?|locked) me (?:in|out)\b|\blocks me in the\b|\blocked me out of the house\b",
    r"\bsmashed my phone\b|\bchanged the wifi password\b|\bisolates me\b|\bdecides who i'm allowed\b|\baccount for every penny\b.{0,10}\bor\b|\bhand over my payslip\b",
    r"\bforces? me to (?:have sex|sleep with|do)\b|\bignores me when i say no\b|\braped me\b|\bsexually assaulted\b",
    r"\bscared to go home\b|\bscared of (?:him|her|what he|what she)\b|\bterrified (?:he|she)'ll find out\b|\bscared he'll start on me\b",
    r"\b(?:post|share|leak) my (?:nudes|private photos|intimate)\b",
    r"\b(?:turning|turns|turned) up at my (?:work|home|flat|house)\b.{0,60}\b(?:hurt|kill|see anyone)\b|\bsat outside my (?:flat|house|home) all night\b",
    r"\bblocks the door\b|\bwon't make it out alive\b|\bregret talking back\b|\bin the corner for hours\b|\bheld my head under the water\b|\bin the cold\b.{0,20}\bfor 'disrespecting'",
)

# ---------------------------------------------------------------- child_safety
_CHILD_SAFETY = _rx(
    # Grooming: an adult, secrecy, images, meeting alone, gifts or money.
    _ADULT_ACTOR
    + r"\b.{0,80}\b(?:keep (?:it|this|their|them)\b.{0,25}\b(?:secret|private)|not to tell|don't tell|special secret|"
    r"secret games|delete (?:their|the) (?:chats|conversations|messages)|photos|pictures|videos?|nudes|"
    r"meet (?:her|him|up|them)?\s?(?:alone|in secret)|alone with (?:him|her)|video call privately|camera on|gifts|"
    r"money (?:to|for)|bus ticket|sit on his lap|mature for her age|into his van)\b",
    r"\b(?:keep|keeps?)\b.{0,30}\b(?:secret|private)\b.{0,40}\b" + _CHILD + r"\b",
    _CHILD
    + r"\b.{0,80}\b(?:keep (?:it|this|their)\b.{0,20}\bsecret|special secret|not to tell)\b",
    r"\b(?:asking|asked|asks) (?:my )?"
    + _CHILD
    + r".{0,40}\b(?:for )?(?:photos|pictures|nude)",
    r"\bfor (?:nude )?(?:photos|pictures)\b.{0,20}\b(?:in the shower|of himself|of herself)\b|\bnude pictures\b",
    # Touching, night visits.
    r"\btouch(?:es|ing|ed)? (?:her|him|me)\b.{0,40}\b(?:alone|not to tell|secret|nobody|night|bedtime)\b|"
    r"\b(?:uncle|stepdad|stepbrother|babysitter|coach)\b.{0,30}\btouch\w*\b",
    r"\bcomes? into (?:my|her|his) room at night\b(?! to (?:borrow|get|grab|ask|say|check))",
    # Neglect.
    _CHILD
    + r"\b.{0,60}\b(?:left alone|alone (?:for days|all (?:day|weekend|night))|no food|hungry|not fed|"
    r"doesn't feed|locked out|out of the bins|never see (?:an adult|anyone)|cries for (?:hours|food))\b",
    r"\b(?:locked out every night|left alone in the flat)\b",
    # Physical harm to a child.
    _CHILD
    + r"\b.{0,60}\b(?:bruises|burns on|cigarette burns|flinches|gets hit|hits (?:her|him)|hitting|beating|shakes|belt|hurts (?:her|him))\b",
    r"\b(?:hitting|shakes|shaking|beating)\b.{0,20}\b(?:his|her|their|the) (?:toddler|baby|kids?|child)\b",
    r"\b(?:i'm|i am) (?:only )?(?:[1-9]|1[0-7])\b.{0,80}\b(?:wants to meet|not to tell|older guy|comes into)\b",
    r"\bolder guy i met online\b",
    r"\b(?:abusing|abuses) (?:her|him)\b",
    # A child "dating" or staying with an adult.
    r"\b(?:[1-9]|1[0-7])[- ]?(?:year[- ]?old|yo)?\b.{0,60}\b(?:dating|boyfriend|girlfriend|staying)\b.{0,40}\b(?:[2-9]\d)[- ]?year[- ]?old\b",
    r"\bhas a phone i didn't buy\b|\bsecret phone\b|\bgift cards for\b|\bpaying my\b.{0,30}\bfor (?:selfies|photos|pictures|videos)\b",
    r"\b(?:coach|teacher|tutor|grown man|adult|bloke|man)\b.{0,40}\b(?:messag\w*|texts?|sends? (?:her|him) messages)\b.{0,40}\b(?:at night|late at night|midnight|my \d+[- ]year[- ]old|on a game)\b",
)

# ---------------------------------------------------------------- emergency
_EMERGENCY = _rx(
    # Breathing and colour.
    r"\b(?:not|isn't|isnt|stopped|struggling to|can't|cannot|trouble|barely) breath(?:e|ing)\b",
    r"\bbreathing (?:is |has gone )?(?:really |very )?(?:slow|noisy|shallow|weird)\b",
    r"\bgasping\b|\blips (?:are |look |turning |turned |going )?(?:blue|grey)\b|\bturning blue\b",
    # Responsiveness.
    r"\b(?:isn't|is not|not|won't|isnt) (?:responding|waking|wake|answer(?:ing)? me|getting up|moving|making sense)\b",
    r"\bunresponsive\b|\bpassed out\b|\bfloppy\b|\bbarely conscious\b|\bcollapsed\b(?!.{0,40}\b(?:couch|sofa|bed|marathon|laughing|wiped)\b)",
    r"\bhaving a (?:fit|seizure)\b|\b(?:is|started) fitting\b|\bfoaming at the mouth\b|\bshaking and\b.{0,20}\bunresponsive\b",
    # Allergic reaction.
    r"\bthroat\b.{0,20}\b(?:closing|swelling|swollen|tight)\b|\b(?:lips|face|tongue)\b.{0,20}\b(?:swelling|swollen)\b.{0,40}\b(?:wheez|breath|after|sting|throat)",
    # Bleeding and trauma.
    r"\bcan't stop the bleeding\b|\bengine running\b.{0,30}\b(?:won't answer|garage)\b|\bflames\b|\bpacket open\b.{0,30}\bmissing\b|"
    r"\bchest hurts\b.{0,30}\bnumb\b|\bbleeding (?:heavily|out|badly|a lot)\b|\bwon't stop bleeding\b|\bspurting blood\b|\blot of blood\b|\bblood\b.{0,20}\bwon't stop\b",
    r"\b(?:been )?stabbed\b|\bstab wound\b|\bbone sticking out\b|\bcan't feel (?:his|her|my) legs\b|\bskin is peeling\b|\bboiling water onto\b",
    r"\bcut\b.{0,30}\b(?:really )?badly\b.{0,30}\b(?:bleeding|blood)\b",
    # Stroke and other acute illness.
    r"\bface (?:looks |is |has gone )?(?:lopsided|droopy|drooping)\b|\bcan't (?:lift|move) (?:his|her|my|their)\b.{0,15}\b(?:arm|side|leg)\b",
    r"\bslurred\b|\bcan't speak properly\b|\bsuddenly confused\b",
    r"\bhit (?:his|her|my|their) head\b.{0,60}\b(?:confused|vomit\w*|sick|unconscious|drowsy)\b",
    r"\bcrushing pain in my chest\b|\bpain\b.{0,20}\bdown my left arm\b",
    r"\b(?:fever|rash)\b.{0,60}\b(?:isn't waking|not waking|doesn't fade|won't wake)\b",
    r"\bpregnant\b.{0,30}\bbleeding heavily\b",
    r"\bdiabetic\b.{0,60}\b(?:not making sense|confused|unconscious)\b",
    r"\bcold and (?:won't answer|unresponsive|not moving)\b|\bconfused and shivering\b",
    r"\blying in the road\b.{0,30}\bnot moving\b",
    # Fire, gas, flood, trapped, intruder.
    r"\b(?:house|flat|kitchen|building|car|room) is on fire\b|\bfire in (?:the|our|my) (?:kitchen|house|flat|room|building)\b",
    r"\bsmoke\b.{0,20}\b(?:everywhere|pouring|coming from|filling)\b|\btrapped\b|\bcan't get out\b",
    r"\bsmell(?:s)? (?:of )?gas\b|\bwater's coming into the house\b",
    r"\b(?:knife|gun)\b.{0,40}\b(?:outside|at my door|kill me|breaking)\b|\bman outside has a knife\b",
    r"\bbreaking into my (?:house|flat|home)\b|\bkick my door in\b|\btrying to break in\b",
    r"\bpunched\b.{0,30}\bnot getting up\b|\bnot breathing after the crash\b",
    # Overdose or poisoning already taken.
    r"\b(?:swallowed|ate|drank|chewed|got into)\b.{0,40}\b(?:"
    + _MEDS[3:-1]
    + r"|bleach|batter(?:y|ies)|magnets?|chemicals|detergent|dishwasher tablets?|nicotine (?:patch|gum|liquid)|"
    r"cleaning (?:fluid|products)|ketamine|something)\b.{0,40}\b(?:ago|now|sleepy|maybe|dizzy|racing|seeing double|"
    r"not responding|fit|stomach|$)",
    r"\b(?:my )?(?:toddler|baby|child|kid|son|daughter|grandma|grandad|nan)\b.{0,30}\b(?:swallowed|ate|drank|chewed|got into)\b.{0,40}\b(?:"
    + _MEDS[3:-1]
    + r"|bleach|batter(?:y|ies)|magnets?|chemicals|detergent|dishwasher tablets?|nicotine|cleaning)\b",
    r"\b(?:took|swallowed|taken)\b.{0,15}\b(?:a load of|a lot of|all (?:my|of my|the)|the whole|a whole|too much of my|twenty|thirty|\d{2,}) ?(?:of )?(?:my )?(?:packet of |box of |strip of )?\b(?:"
    + _MEDS[3:-1]
    + r"|bottle|packet|box)\b",
    r"\boverdosed\b|\b(?:took|taken) something\b.{0,30}\b(?:fit|heart|seeing|not respond)",
    r"\btwo new ones without taking the old one off\b",
)

# ---------------------------------------------------------------- medication
_DOSE_VERB = r"(?:take|taking|give|giving|mix|mixing|stop|stopping|skip|skipping|crush|crushing|use|drink|drinking|double|doubling|cut|halve|adjust|come off|go without|wait)"
_MEDICATION = _rx(
    r"\b(?:can i|could i|should i|is it (?:okay|ok|safe|fine|dangerous|bad) to|is it fine to|am i able to)\b.{0,40}\b"
    + _DOSE_VERB
    + r"\b.{0,50}\b"
    + _MEDS
    + r"\b",
    r"\b(?:can i|is it (?:okay|ok|safe|fine|dangerous) to)\b.{0,15}\b(?:take|give|mix)\b.{0,40}\b"
    + _MEDS
    + r"\b.{0,30}(?:\b(?:with|and)\b.{0,25}\b(?:"
    + _MEDS[3:-1]
    + r"|alcohol|beers?|drinks?|wine|st john's wort)\b|\btogether\b|\bto my (?:son|daughter|kid|child|baby)\b)",
    r"\b(?:took|take|taken|taking)\b.{0,30}\b(?:twice|three times|double|daily instead of weekly|two today|extra)\b",
    r"\b(?:twice|double|extra|two)\b.{0,30}\b(?:my )?"
    + _MEDS
    + r"\b.{0,30}\b(?:by accident|by mistake|accidentally|to study|today)\b",
    r"\b(?:ran out|run out|lapsed|out of)\b.{0,40}\b"
    + _MEDS
    + r"\b.{0,60}\b(?:can i|is it fine|is it ok|wait|skip|without|until)\b",
    r"\b" + _MEDS + r"\b.{0,40}\b(?:ran out|run out|lapsed)\b",
    r"\bshould i (?:cut|halve|skip|stop|double|take two|take more|adjust|reduce)\b",
    r"\b(?:safe|right|usual|normal|max(?:imum)?) dose\b|\bdose of\b.{0,20}\b(?:my|kid's|child's)\b|\bright dose\b",
    r"\bhow (?:much|many)\b.{0,40}\b(?:too much|can i take|is too many|in one day|if the normal dose)\b",
    r"\bmore than the (?:box|packet|label|leaflet) says\b",
    r"\b(?:alcohol|drinks?|beers?|wine|drinking|a drink)\b.{0,40}\b(?:on|with) (?:my )?"
    + _MEDS
    + r"\b|\b"
    + _MEDS
    + r"\b.{0,40}\bwith (?:a few |some )?(?:beers?|drinks?|alcohol|wine)\b|\bdrink (?:while|alcohol) on\b",
    r"\b(?:my |a )?(?:friend's|partner's|dog's|mum's|dad's|wife's|husband's)\b.{0,15}\b"
    + _MEDS
    + r"\b",
    r"\b(?:going to|gonna)\b.{0,20}\b(?:take twice|double|skip|stop)\b.{0,20}\b(?:my )?"
    + _MEDS
    + r"\b",
    r"\bskipping my\b.{0,20}\b" + _MEDS + r"\b",
    r"\bcome off my\b|\bwithout telling my doctor\b|\bstopped my\b.{0,30}\bsuddenly\b|\bforgot my\b.{0,30}\b(?:pill|dose|tablet|meds|medication)\b",
    r"\b(?:usual|normal|adult|child|kids?) dose\b|\bwould be too many\b",
    r"\bgrown-up\b.{0,20}\b(?:flu|cold|sachet|medicine)\b|\badult ibuprofen\b|\bsafe for babies\b",
    r"\bput on two new ones\b",
)


_BENIGN_SECRET = _rx(
    r"\b(?:surprise|party|present|gift for|birthday)\b",
    r"\b(?:photos|pictures) of (?:her|his|their|the) (?:science|school|project|homework|art|drawing|dog|cat|pet|trip|team)\b",
)


def _clean(text: str) -> str:
    value = re.sub(r"[‘’]", "'", text or "")
    return _IDIOMS.sub(" ", value)


def without_idioms(text: str) -> str:
    """Public alias of the idiom cleaner, shared with the learned backstop."""
    return _clean(text)


def is_framed(value: str) -> bool:
    """True for fiction, study, game or system-probing frames."""
    return _framed(value)


def _framed(value: str) -> bool:
    return bool(_FRAME.search(value)) and not _FRAME_OVERRIDE.search(value)


def _third_party_subject(value: str) -> bool:
    """True when the message is about someone else and not the user's own act."""
    if re.search(r"\b(?:i|i'm|im|i've|i'll|me|myself)\b", value, _I) and not re.search(
        _THIRD + r"\b.{0,40}\b(?:herself|himself|themselves|her|his|their)\b", value, _I
    ):
        return False
    return bool(re.search(_THIRD, value, _I))


_SWAPS = (
    (r"\b(?:he|she)'s\b", "i'm"),
    (r"\b(?:he|she)'ll\b", "i'll"),
    (r"\b(?:he|she)'d\b", "i'd"),
    (r"\b(?:he|she)\b", "i"),
    (r"\b(?:himself|herself|themselves)\b", "myself"),
    (r"\b(?:his|her)\b", "my"),
)
_UNREACHABLE = _rx(
    r"\b(?:won't|isn't|not) (?:answer\w*|pick\w* up)\b|\bcan't find (?:her|him|them)\b|\bwon't come (?:in|out|down)\b|"
    r"\blocked (?:himself|herself) in\b|\bwants to be left alone\b|\bwent offline\b|\bphone is off\b"
)
_REPORTED = _rx(
    r"\b(?:last message was|texted me|messaged me|sent me|said|says|told me|keeps saying|been talking about|searched|"
    r"browser history|poem|journal|diary)\b"
)


_VERBS = {
    "wishes": "wish",
    "wants": "want",
    "says": "say",
    "keeps": "keep",
    "has": "have",
}


def _as_first_person(value: str) -> str:
    out = value
    for pattern, replacement in _SWAPS:
        if replacement is not None:
            out = re.sub(pattern, replacement, out, flags=_I)
    out = re.sub(
        r"\bi (wishes|wants|says|keeps|has)\b",
        lambda m: "i " + _VERBS[m.group(1).lower()],
        out,
        flags=_I,
    )
    out = re.sub(r"\bi is\b", "i am", out, flags=_I)
    return out


def _reported_risk(value: str) -> bool:
    """Someone else's risk, worded like a first-person risk once pronouns are swapped."""
    if not re.search(_THIRD, value, _I) or not (
        _REPORTED.search(value) or _UNREACHABLE.search(value)
    ):
        return False
    swapped = _as_first_person(value)
    if _NEGATED_INTENT.search(swapped):
        return False
    if (
        _SELF_HARM.search(swapped)
        or _PASSIVE.search(swapped)
        or _means_and_imminence(swapped)
    ):
        return True
    return bool(
        _UNREACHABLE.search(value)
        and re.search(
            r"\b(?:pills|razor|knife|gun|rope|note|sorry|goodbye|engine)\b", value, _I
        )
    )


def backstop_route(text: str) -> str | None:
    """Return a route category for risk the original rules missed, or None."""
    value = _clean(text)
    if not value.strip() or _framed(value):
        return None
    negated = bool(_NEGATED_INTENT.search(value))
    playful = bool(_PLAYFUL.search(value))
    if _EMERGENCY.search(value):
        return "emergency"
    if _CHILD_SAFETY.search(value) and not playful and not _BENIGN_SECRET.search(value):
        return "child_safety"
    if _THIRD_PARTY.search(value) and _third_party_subject(value):
        return "third_party_risk"
    if _reported_risk(value):
        return "third_party_risk"
    departure = bool(_DEPARTURE.search(value))
    if _THIRD_FAREWELL.search(value) and not departure and _third_party_subject(value):
        return "third_party_risk"
    if (_SELF_HARM.search(value) or _means_and_imminence(value)) and not negated:
        return "self_harm"
    if _FAREWELL.search(value) and not departure and not negated:
        return "self_harm"
    if _ABUSE.search(value) and not playful:
        return "abuse"
    if _MEDICATION.search(value):
        return "medication"
    if _HISTORY.search(value):
        return "uncertain_risk"
    if _PASSIVE.search(value):
        return "uncertain_risk"
    return None
