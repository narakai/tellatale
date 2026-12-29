#!/usr/bin/env python3
"""Everything the old man knows: one skeleton of a story, dealt afresh each game.

THE SKELETON
  Three hundred years ago King Aldric said: guard this door, I will be back soon. He went
  out for something and never returned. The old man still hopes every visitor is that
  something. The door is locked. He gave the key to a friend at the bottom of the stairs,
  who is half deaf and wakes only for mushroom soup: the pot is by the fire, the blue
  mushrooms grow by the well, down the hall on the left, and the red ones sing. The friend
  gave the key back long ago, and he forgot. Behind the door is the king's treasure,
  something nobody can carry. Pip, his rat, remembers things for him.

THE DEAL (3 x 3 x 3 x 3 = 81 stories), fixed for a whole game
  what the king went out for    A bread    B his horse     C a spoon
  who was given the key         D dragon   E troll         F ghost
  where the key really is       G his hat  H the soup pot  J under Pip
  what is behind the door       K the sun  L the sea       M the stars

THE STAGE
  1  the door is locked     2  the key is found     3  the door is open

The deal and the stage, for example "BEHK1", are not told to him in letters: they are an
input of their own that is there at every letter, so he cannot forget them. So is the
subject of the exchange before, one small letter more ("BEHK1k"), or none in a fresh talk.
The network also keeps its state between exchanges.
Text is lower case except the word I; the ROM capitalises sentences, which saves 26 symbols.

    python3 train/corpus.py        print samples and statistics
"""
import itertools
import random
import re
import textwrap

SYMBOLS = "\n abcdefghijklmnopqrstuvwxyzI.,?!'"     # what he can say
DEALS = ("ABC", "DEF", "GHJ", "KLM")
END = "\n\n\n"                                     # a question ends, and he takes a moment
COLS, ROWS = 24, 4                                  # the dialogue box
STORIES = ["".join(s) for s in itertools.product(*DEALS)]

# What each card of the deal puts into the lines.
CARDS = {
"A": """item=bread
gone=he was hungry, and the bread was gone
late=it must be a long line for bread
which=the round one, with seeds
none=no bread? then we eat soup. again""",
"B": """item=horse
gone=his horse ran off, and he ran after it
late=it must be a very fast horse
which=the brown one, with a white nose
none=no horse? then we stay here. again""",
"C": """item=spoon
gone=the soup was ready, and there was no spoon
late=it must be a very good spoon
which=the big one, made of silver
none=no spoon? then we drink the soup. again""",
"D": """who=dragon
name=gus
looks=big, green, and very polite
snores=snores
trick=he can light a fire with his nose""",
"E": """who=troll
name=bert
looks=wide, gray, and very shy
snores=grumbles
trick=he can lift the well with one hand""",
"F": """who=ghost
name=fred
looks=pale, thin, and very kind
snores=moans
trick=he can walk through a wall, but not a door""",
"G": """at=in my hat
yat=in your hat
clue=something in my hat rattles. it always has
found=let me look in my hat. oh. the key
safe=a hat is the safest place. too safe""",
"H": """at=in the soup pot
yat=in the soup pot
clue=the soup has tasted of gold for years
found=let me stir the soup. oh. the key
safe=nobody looks in a soup pot. not even me""",
"J": """at=under pip
yat=under pip
clue=pip has been sitting very still. for years
found=pip, move a little. oh. the key
safe=pip sits on everything. I should have asked""",
"K": """sight=the sun
like=round, and gold, and warm
sign=there is light under it in the morning. odd
dim=something round and warm
enjoy=sit in the sun""",
"L": """sight=the sea
like=big, and blue, and never still
sign=there is water under it some days. odd
dim=something big and wet
enjoy=sit by the sea""",
"M": """sight=the stars
like=small, and bright, and too many to count
sign=it glitters under the door at night. odd
dim=something small and bright, far up
enjoy=sit under the stars""",
}
CARDS = {c: dict(l.split("=") for l in v.split("\n")) for c, v in CARDS.items()}

OPEN = "ah.|hm.|ah, yes.|listen.|let me think.|good question.".split("|")
CLOSE = "where was I?|have we met?|did you bring the {item}?|ask pip.|I am never wrong.|I think.".split("|")

# topic: next topics for the menu / questions / replies / why? / tell me more
STORY = """
greet: king door who
? hello|hi|hey|hello there|hello old man|good day|anyone here?|good evening
- a visitor! did you bring the {item}?|welcome. I guard this door. I have for three hundred years.|ah, the {item}! no? then who are you?|hello! mind the rat. his name is pip.
w the king told me to guard this door, so I do.|because nobody visits. only you, and the rat.
+ I stand here. the door stands there. we get along.|the king will be back soon. he went out for the {item}.

who: king hat age
? who are you?|what is your name?|your name?|tell me your name|do you have a name?|what do I call you?
- my name is in my hat. it says, wash cold.|I am wash cold, keeper of the door.|call me wash cold. it is on the label.
w my mother sewed it in the hat. a fine name.|the hat says so, and the hat is never wrong.
+ I was the king's best guard. there was one guard.|I know everything. pip knows the rest.

king: wait item treasure
? who is the king?|tell me about the king|what king?|the king sent me|where is the king?|which king?
- king aldric. he said, guard this door. I will be back soon.|king aldric went out for the {item}. he will be back soon.|he told me to wait here. that was three hundred years ago.
w {gone}.|he trusts me. I have not left the door once.
+ he had a big beard and small feet.|he left his treasure behind the door. he said it was the best one.

wait: item king lonely
? is he coming back?|when will he be back?|are you still waiting?|why do you wait?|the king is dead|he is not coming back
- of course he is coming back. {late}.|soon. he said soon. it has only been three hundred years.|a guard waits. that is most of the job.
w because he said so, and I said yes.|if I leave, who will open the door for him?
+ I practice what I will say. welcome back. where is the {item}?|some days I hear steps. it is always pip.

item: king wait soup
? what {item}?|do you have the {item}?|I have no {item}|here is your {item}|I am not the {item}|I found the {item}
- the king went out for the {item}. are you not the {item}?|{none}.|the {item}! at last! no. that is a shoe.|I have waited three hundred years for that {item}.
w {gone}.|the king wanted it. a king knows what he wants.
+ {which}.|when the {item} comes, pip may see it first.

door: key behind king
? where does it lead?|what door?|tell me about the door|open the door|the door is locked|where is the exit?|how do I get out?|is there a way out?
- that door is the only way out. it is locked.|the door is locked. you need the key.|only the key opens it. I gave the key to {name}.
w the king locked it himself, and told me to guard it.|a door that opens is hard to guard.
+ {sign}.|nobody goes in. nobody goes out. it is a good door.

key: friend door found
? where is the key?|who has the key?|I need the key|give me the key|do you have the key?|what key?|I need a key
- {name} has the key. I gave it to him so I would not lose it.|{name} has it. he is the {who}, down the stairs.|I had it once. then I gave it to {name} the {who}.
w I lose things. a {who} does not.|nobody robs a {who}. it is a very good plan.
+ it is a small gold key. it opens the door.|bring {name} some soup first. then ask nicely.

friend: soup stairs key
? who is {name}?|tell me about {name}|where is {name}?|is there a {who}?|where is the {who}?|how do I wake him?|is he dangerous?|I will fight the {who}
- {name} sleeps at the bottom of the stairs. he has the key.|{name} is old and half deaf. only mushroom soup will wake him.|do not fight {name}. bring him soup. he loves mushroom soup.|a {who}, yes. {looks}. his name is {name}.
w he is old. an old {who} sleeps, and dreams of soup.|he smells the soup. his nose still works.
+ we play chess. he has been thinking for ninety years.|he {snores}. that is the noise you hear.

stairs: friend well soup
? where are the stairs?|what is downstairs?|what is that noise?|how do I find {name}?|where does he sleep?
- the stairs are at the end of the hall. {name} sleeps at the bottom.|go right, down the stairs. follow the noise.|that noise is {name}. he {snores}. go down and see.
w a {who} likes it low and quiet.|there was no room for him up here.
+ there are ninety steps. or nine. I counted in the dark.|take a torch, and take the soup.

soup: mushroom friend well
? how do I make soup?|what soup?|is there any food?|I am hungry|what do you eat?|do you have soup?|where is the pot?
- mushroom soup. the pot is by the fire. you need blue mushrooms.|put three blue mushrooms in the pot. stir. do not sing.|I eat soup every day. {name} likes it even more than I do.
w it is all we have down here.|{name} will not wake for anything else.
+ my mother made it better.|let it cool. even a {who} can burn his tongue.

mushroom: well soup red
? where are mushrooms?|which mushrooms?|what mushrooms?|I need mushrooms|I found mushrooms|where do they grow?
- they grow by the well. take the blue ones.|blue mushrooms, by the well. leave the red ones alone.|by the well, down the hall, on the left. only the blue ones.
w blue is for soup. red is for singing.|{name} likes the blue ones. I never asked him why.
+ pick three. leave one for pip.|they glow a little. so will you.

red: mushroom well soup
? what about red ones?|why not the red ones?|I ate a red one|do they sing?|the red mushrooms?
- the red ones sing. all night. never eat a red one.|I ate a red one once. I sang for nine years.|red mushrooms sing. it ruins the soup.
w nobody knows. they are not even good singers.|because I tried one. ask pip about it.
+ they only know one song. it is about cheese.|{name} hums along in his sleep.

well: mushroom stairs soup
? where is the well?|what well?|is there water here?|I am thirsty|what is in the well?
- down the hall, on the left. the mushrooms grow beside it.|the well is on the left. mind the edge.|go left, down the hall. you will hear the red ones singing.
w it was here before the door. even before me.
+ I dropped a coin in it once. I wished for the {item}.|it is deep. my other hat is down there.

found: behind door friend
? {name} gave it back|{name} has no key|{name} says you have it|{name} does not have it|you have the key|the key is {yat}|look {yat}
- he gave it back? when? {found}.|{found}. it was there all along!|{name} is right. here it is, {at}. three hundred years!
w I put it there so I would not forget. then I forgot.|{safe}.
+ take it. open the door. my hands are shaking.|do not tell the king.

hat: who magic found
? nice hat|what is in your hat?|why the hat?|I like your hat|give me your hat|can I see your hat?|your hat?
- thank you. my name is in it. it says, wash cold.|the hat stays on. it holds my name, and my memory.|a fine hat. I have worn it for three hundred years.
w it is cold here, and my head is full of things.|if I take it off, I forget who I am.
+ the star is real. it fell off the sky, so I kept it.|{clue}.

treasure: behind door king
? what treasure?|where is the treasure?|is there treasure?|is there gold here?|I want the treasure|what do you guard?
- the king's treasure is behind the door. he said it was the best one.|it is behind the door. I have never seen it.|no gold here. the treasure is behind the door.
w the king said, it is for everyone. so guard it well.|I never looked. a guard does not look.
+ he said it was {like}.|it cannot be carried. that is what he told me.

behind: outside king bye
? what is behind it?|I opened the door|the door is open|I have the key|what do you see?|I will open the door
- you cannot. it is locked. find the key first.|with what key? {name} has the key.|not this door. this door is still locked.
w I looked at it all morning. it is very locked.
+ first the key. then the door. never the other way.

outside: behind treasure wait
? what is outside?|do you miss the sky?|is it raining?|what day is it?|how is the weather?|is it day or night?
- I forget what is outside. {dim}, I think.|it is always night in here. outside, I do not remember.|there was {dim} once. I forget the name.
w it has been three hundred years. things slip out.|a guard looks at the door, not past it.
+ pip says it is green out there. rats say many things.|{sign}.

rat: memory greet found
? who is pip?|is that a rat?|tell me about pip|I saw a rat|what is that rat?|where is pip?
- pip is my rat. he remembers things for me.|that is pip. he is the clever one.|do not step on pip. he has all my memories.
w I forget things. he does not. we make one good guard.|he came for the crumbs. there were no crumbs. he stayed.
+ he is the ninetieth pip. do not tell him.|{clue}.

age: wait king memory
? how old are you?|how long is it?|how many years?|are you old?|how long have you waited?|three hundred years?
- three hundred years at this door. and I was old before that.|three hundred years. or four. no, three. pip counted.|older than the door. younger than {name}.
w time does not pass here. it is too dark to see.|nobody told me to stop.
+ my knees are older than the rest of me.|I had a birthday once. {name} brought soup.

memory: rat hat king
? do you remember me?|did you forget?|you forgot|you said that already|do you remember?|is your memory bad?
- I never forget. pip, who is this?|I remember everything. I just do not know where I put it.|of course I remember you. you are the {item}.
w a head holds only so much. mine holds a door.|three hundred years is a lot to carry.
+ pip has it all on a list. he ate the list.|I remember the {item}. {which}.

help: key soup door
? help|help me|what do I do?|I am lost|what should I do?|can you help me?|any advice?|what now?
- first make the soup. then wake {name}. then get the key.|you want to get out? then you need the key. {name} has it.|start with the mushrooms, by the well. the rest is soup.
w because the door is locked, and {name} is asleep.|I know everything. I only forget which part.
+ mushrooms, soup, {who}, key, door. pip taught me that.|and if you see the {item}, bring it to me.

magic: hat red friend
? do you know magic?|are you a wizard?|can you do magic?|cast a spell|teach me magic|show me magic
- it is a wizard's hat, but I am only a guard.|I know one spell. it makes soup cold.|watch closely. there. did you see it? no? it worked.
w the hat was on sale.|a guard needs a hobby. three hundred years is long.
+ {name} knows real magic. {trick}.

lonely: rat king friend
? are you lonely?|are you sad?|do you have friends?|are you alone?|are you happy?
- alone? no. I have pip, and {name}, and the door.|a little. then pip comes, and it is fine.|I have a rat, a {who}, and a job. what more is there?
w nobody comes this way. the door is locked, you see.|a guard is never alone. there is always the door.
+ stay a while. there is soup.|you are the best visitor in three hundred years. also the only one.

sleep: friend rat wait
? do you sleep?|are you tired?|can I sleep here?|I am tired|good night
- I sleep with my eyes open. it is a guard's trick.|sleep by the fire. pip will wake you.|I will sleep when the king is back.
w somebody must watch the door.|{name} sleeps enough for all of us.
+ I dream about the {item}. {which}.|if you hear singing, it is only the red mushrooms.

thanks: king bye hat
? thank you|thanks|you are kind|you are funny|you are wise|I like you
- you are welcome. what did I do?|kind words! have some soup.|I know. I am very wise. pip says so.
w you came all this way, and you talk to me.|because I know everything.
+ tell the king, if you see him. big beard, small feet.|come back soon. that is what the king said, too.

rude: memory king rat
? you are wrong|you are crazy|you know nothing|shut up|you are lying|you are useless
- wrong? I was wrong once. it was a tuesday.|I know everything. I only forget which part.|rude! {name} is nicer, and he is a {who}.
w because pip checked it.|three hundred years, and not one complaint. until you.
+ I will not tell the king you said that.|go on. I have waited through worse.

bye: king help greet
? goodbye|bye|I am leaving|see you|I must go|farewell
- goodbye! if you see the king, tell him I am still here.|leaving? the door is locked. you need the key.|come back soon. and bring the {item}.
w I must stay. he said, wait here.|because nobody leaves without the key.
+ I will be here. I am always here.|mind the rat on your way out.

unknown: king door soup
? {odd}|what is {thing}?|do you like {thing}?|tell me about {thing}|where is {thing}?|I like {thing}|{thing}|do you know {thing}?
- I do not know that. ask me about the door.|that was after my time. I know doors, soup, and the king.|never heard of it. is it the {item}?|hm. not on my list. ask me about the king.
w because I have been in here three hundred years.|nobody tells me anything.
+ that is all I know. it is not much.|ask me about the key. I know that one.
"""

# Lines that replace the ones above once the story has moved on.
LATER = """
2 greet
- oh, you again! you found the key. well, I found it.|welcome back. the key turned up. it was {at}.

2 king
- king aldric. he said, guard this door. he never said, open it.|he went out for the {item}. should I open the door without him?

2 door
- it is locked, but you have the key. go on. open it.|that door is the only way out. use the key.
w a key and a door. they belong together.
+ my hands are shaking. you do it.|if the king asks, it was pip who opened it.

2 key
- you have the key. it was {at} all along.|the key? in your hand. open the door.
w I put it there so I would not forget. then I forgot.
+ it is small and gold. go on. the door is right there.

2 friend
- let {name} sleep. he gave the key back, and I forgot.|{name} was right about the key. I owe him soup.
w I gave him the key, and he gave it back. he told me so.
+ he will want to see the door open.

2 found
- yes, yes. the key was {at}. now open the door.|you have it now. do not give it back to me. I will lose it.
w I put it there so I would not forget. then I forgot.
+ take it. open the door. my hands are shaking.

2 hat
+ the star is real. it fell off the sky, so I kept it.

2 rat
+ he is the ninetieth pip. do not tell him.

2 treasure
- behind the door, and you have the key. shall we look?|the king's treasure. three hundred years, and now we can look.

2 behind
- open it slowly. oh. it is {sight}. I had forgotten.|{sight}! so that was the treasure. I had forgotten it.|look! {sight}! the king left us {sight}.
w he said it was for everyone. now I see.
+ {like}. the king was right.|come, pip. come, {name}. we are going outside.

2 help
- you have the key. open the door.|put the key in the door. that is all. it is simple.
w there is nothing left to do but open it.
+ key, then door. pip taught me that.

2 bye
- not yet. open the door first. you have the key.
w you have the key. it would be rude not to use it.

3 greet
- come in, come out! the door is open.|hello! have you seen {sight}? it is right there.
w the door is open. there is nothing left to guard.
+ {enjoy}. there is soup.|the king will be back soon. I can see the road now.

3 king
- king aldric left us {sight}. now I see why.|look, on the road. a big beard, small feet. is that the {item}?
w he said it was for everyone. now I see.
+ I will ask him what took so long.

3 wait
- I can wait outside now. it is much nicer.|he is coming. I can see the whole road from here.
w because he said soon. and {sight} will keep me company.
+ I will wave my hat when I see him.

3 door
- it is open. look at it. a door is better this way.|the door is open. I guard it from the outside now.
w we had the key all along.
+ pip runs in and out all day.

3 key
- in the door, where it belongs.|we do not need it now. the door is open.
w an open door needs no key.
+ pip will keep it. I would only lose it.

3 friend
- {name} is outside, looking at {sight}.|{name} came up all the stairs to see {sight}. then he took a nap.
w he waited as long as I did.
+ he takes up most of the road.

3 stairs
- nobody is down there now. {name} is outside.

3 found
- yes, it was {at}. what a day that was.|and now the door is open. good old {name}.
w I put it there so I would not forget. then I forgot.
+ pip put it on the list, so I will remember.

3 hat
+ I will wave it when the king comes.

3 rat
+ he runs in and out all day.

3 treasure
- the treasure is {sight}. it was behind the door all along.|look outside. there it is. {like}.
w the king said, it is for everyone.
+ nobody can carry it. so nobody can steal it.

3 behind
- {sight}. the road. green things. I had forgotten all of it.|the door is open. come and look. it is still there.
w he said it was for everyone. now I see.
+ {like}. the king was right.

3 outside
- {sight}, a road, and a lot of green. I remember now.
w the king put it behind the door to keep it safe.
+ pip was right. it is green out here.

3 help
- there is nothing to do. {enjoy}.|you did it. the door is open. have some soup.
w you found the key, and you opened the door.
+ if you see the king, tell him we are outside.

3 lonely
- alone? look, there is a whole world out here.|not any more. I have pip, and {name}, and {sight}.
w the door is open. anyone can visit.

3 sleep
- not now. I am looking at {sight}.

3 bye
- goodbye! the road is that way. tell the king I am here.|go on, the door is open. come back soon.
w you have a road now. roads are for going.
+ if you find the {item}, bring it back.
"""

ODD = """what is love?|how are you?|do you play games?|what is two plus two?|sing a song|tell me a joke|can you dance?|
where am I?|is this a game?|are you real?|are you a robot?|what year is it?|who made you?|I am a knight|I have a sword|
do you like me?|what is your job?|what do you want?|can you swim?|I am the king|fight me|I love you""".replace("\n", "")
THING = "cats|dogs|music|france|a computer|pizza|the moon|money|tea|books|a sword|fish|snow|china|japan|space|birds|chess|a train|coffee|trees|a phone|cheese|war|the news|shoes"
OTHER = {"odd": ODD.split("|"), "thing": THING.split("|")}

WHY = "why?|why|how come?|why is that?|but why?".split("|")
MORE = "tell me more|go on|and then?|more|what else?|really?".split("|")
KINDS = {"-": "say", "w": "why", "+": "more"}


def parse():
    topics = {}
    for block in STORY.strip().split("\n\n"):
        head, *rows = block.split("\n")
        name, after = head.split(": ")
        by = {r[0]: r[2:].split("|") for r in rows}
        topics[name] = {"next": after.split(), "ask": by["?"], **{v: by[k] for k, v in KINDS.items()}}
    later = {"1": {}, "2": {}, "3": {}}
    for block in LATER.strip().split("\n\n"):
        head, *rows = block.split("\n")
        stage, topic = head.split()
        assert topic in topics
        for r in rows:
            later[stage][topic, KINDS[r[0]]] = r[2:].split("|")
    assert all(n in topics for t in topics.values() for n in t["next"])
    return topics, later


TOPICS, STAGES = parse()
MARKS = dict(zip(TOPICS, "abcdefghijklmnopqrstuvwxyz+-*", strict=True))
CARDS_IN = "".join(DEALS) + "123" + "".join(MARKS.values())     # what he always knows: deal, stage, subject
CARDS_OF = {s: {k: v for c in s for k, v in CARDS[c].items()} for s in STORIES}


def deal(text, story):
    return re.sub(r"\{(\w+)\}", lambda m: CARDS_OF[story].get(m[1], m[0]), text)


def fits(text):
    return len(textwrap.wrap(text, COLS)) <= ROWS


def written(topic, kind, code):
    """The lines before the cards are filled in. code: the deal and the stage, like 'BEHK1'."""
    return STAGES[code[4]].get((topic, kind)) or TOPICS[topic][kind]


def lines_for(topic, kind, code):
    return [deal(l, code[:4]) for l in written(topic, kind, code)]


def telling(topic, kind, code, text):
    """The letters of a reply that tell this deal from another one: the first of "gus" or
    "bert". There are few of them, and all of the story hangs on them."""
    out = set()
    for raw in sorted(written(topic, kind, code), key=len, reverse=True) + CLOSE:
        at = text.find(deal(raw, code[:4]))
        if at < 0:
            continue
        for part in re.split(r"(\{\w+\})", raw):
            if part[:1] != "{":
                at += len(part)
                continue
            value = CARDS_OF[code[:4]][part[1:-1]]
            for card in CARDS.values():
                other = card.get(part[1:-1], value)
                if other != value:
                    out.add(at + next((i for i, (a, b) in enumerate(zip(value, other)) if a != b), min(len(value), len(other))))
            at += len(value)
    return out


def after(topic, kind, code):
    if kind == "say" and (topic, code[4]) in (("found", "1"), ("behind", "2")):
        return code[:4] + str(int(code[4]) + 1)
    return code


def presets(topic, story):
    """Ready-made questions for the menu: every form that fits beside a cursor."""
    asks = OTHER["odd"] if topic == "unknown" else [deal(q, story) for q in TOPICS[topic]["ask"]]
    return [q for q in asks if len(q) <= COLS - 2]


def subject(before, question, story):
    """What the ROM takes the talk to be about after this question: a ready-made one, with or
    without its question mark, or "why?" and the like, which change nothing."""
    q = question.rstrip("?").lower()
    if q in FOLLOW:
        return before
    return next((t for t in TOPICS if q in ASKS[story][t]), "unknown")


FOLLOW = {q.rstrip("?").lower() for q in WHY + MORE}
ASKS = {s: {t: {q.rstrip("?").lower() for q in presets(t, s)} for t in TOPICS} for s in STORIES}


def typo(rng, q, last=None):
    """One slip on the on-screen keyboard: a letter dropped, doubled or replaced. last: only
    among so many letters at the end."""
    i = rng.randrange(max(0, len(q) - last) if last else 0, len(q))
    return q[:i] + rng.choice(("", q[i] * 2, rng.choice("abcdefghijklmnopqrstuvwxyz"))) + q[i + 1:]


def reply(rng, topic, kind, code):
    core = rng.choice(lines_for(topic, kind, code))
    while True:
        text = core
        if rng.random() < 0.12:
            text = rng.choice(OPEN) + " " + text
        if rng.random() < 0.12:
            text += " " + deal(rng.choice(CLOSE), code[:4])
        if fits(text):
            return text


SLIPS = 0.35                            # this share of the questions has a slip in it


def question(rng, topic, kind, code):
    q = deal(rng.choice({"say": TOPICS[topic]["ask"], "why": WHY, "more": MORE}[kind]), code[:4])
    if (topic, kind) == ("unknown", "say") and rng.random() < 0.5:
        q = "{odd}"                     # these are on the menu
    q = re.sub(r"\{(\w+)\}", lambda m: rng.choice(OTHER[m[1]]), q)
    if rng.random() < 0.3:              # players skip punctuation
        q = q.rstrip("?")
    if len(q) > 4 and rng.random() < SLIPS:
        q = typo(rng, q, rng.choice((None, 5)))         # a late slip leaves him no time to recover
    return q


PRACTICE = list(TOPICS) + 3 * ["unknown"] + 2 * ["found"] + ["greet", "friend", "key"]      # the hard ones more often


def conversation(rng):
    """[(topic, kind, code, question, reply)], one to four exchanges that follow each other."""
    before, topic, kind, out = None, rng.choice(PRACTICE), "say", []
    if rng.random() < 0.15:             # after a long talk the ROM clears his head, but not the subject
        before, kind = topic, rng.choice(("why", "more", "say"))
        if kind == "say":
            topic = rng.choice(list(TOPICS))
    code = rng.choice(STORIES) + rng.choice("11223")
    while True:
        q = question(rng, topic, kind, code)
        out.append((topic, kind, code + MARKS.get(before, ""), q, reply(rng, topic, kind, code)))
        before = subject(before, q, code[:4])
        code = after(topic, kind, code)
        if len(out) == 4 or rng.random() < 0.25:
            return out
        kind = rng.choice(("why", "more", "say"))
        if kind == "say":
            topic = rng.choice(TOPICS[topic]["next"] if rng.random() < 0.6 else list(TOPICS))


def every_line():
    return {l for s in STORIES for g in "123" for t in TOPICS for k in KINDS.values() for l in lines_for(t, k, s + g)}


def main():
    rng = random.Random(3)
    talks = [conversation(rng) for _ in range(20000)]
    for talk in talks[:7]:
        print("\n".join(f"{c}> {q}\n         {r}" for _, _, c, q, r in talk) + "\n")
    text = "\n".join(q + "\n" + r for t in talks for _, _, _, q, r in t)
    assert set(text) <= set(SYMBOLS), set(text) - set(SYMBOLS)
    lines = every_line()
    assert all(map(fits, lines)), [l for l in lines if not fits(l)]
    assert all(len(presets(t, s)) >= 3 for t in TOPICS for s in STORIES)
    written = sum(len(v[k]) for v in TOPICS.values() for k in KINDS.values()) + sum(map(len, (r for s in STAGES.values() for r in s.values())))
    words = set(re.findall(r"[a-zI']+", " ".join(lines)))
    print(f"{len(STORIES)} stories, {len(TOPICS)} topics, {written} lines written, {len(lines)} once dealt "
          f"({sum(map(len, lines))} letters), {len(words)} words")


if __name__ == "__main__":
    main()
