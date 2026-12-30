"""Meetings: somebody x some trouble x somewhere. The network puts them together.

WHO they are is written once for each; TROUBLES are written once for all of them. More blanks:
  {who} an ogre   {the} the ogre   {he} {him} {his}   {where} on the bridge   {thing} what is lost
  {thanks} {hits}   how this one thanks you, how this one hits you
  {reward} {loot}   what you get, from a friend or not: the program throws the dice for it
More things that can happen: friend, cold (you left somebody alone), promise, reward, loot,
use thing. `foe` may be fought; `thing`: you have what is lost; `missing`: you have not.
"""

WHERE = {
    "forest": "under a tree", "bridge": "on the bridge", "mine": "in the tunnel",
    "chapel": "in the chapel", "crypt": "between the graves", "tower": "on the stairs",
}

ARRIVE = "{who} sits {where}. | {where} you meet {who}. | something moves {where}. it is {who}."

# a name: he or she | places | troubles that make no sense for him
WHO = """
@ wolf | he | forest bridge mine crypt | lost guards
thanks: he puts his head on your knee. | he walks with you for a while.
hits: he bites. | he gets your arm.
help: a wolf jumps in, all teeth. the dragon stops, and nobody moves. | something howls on the stairs. the dragon looks round, and that is enough.
after: in winter a wolf sleeps at your door. | something eats from your table at night. you leave the door open.
memory: far away a wolf howls.
@ goblin | he | forest bridge mine tower |
thanks: he gives you his best button. | he shows you his knife. he made it.
hits: he kicks your knee. | he throws a pan.
help: a goblin runs in with a pan on his head. the dragon has to laugh. | the goblin has come, and he has brought nineteen cousins.
after: a goblin learns to bake in your kitchen. he is not good. | nineteen goblins know your name. they cannot write it.
memory: somewhere a goblin sings.
@ ogre | he | forest bridge mine tower |
thanks: he hugs you. something cracks. | friend, he says. it is a new word for him.
hits: he sits on you. | he throws you like a stone.
help: the ogre comes up the stairs. it takes a while. then he holds the dragon. | no, says the ogre, and holds the dragon by the tail.
after: one of your guests needs two chairs. he is always welcome. | the ogre has a song about you. it is terrible.
memory: the ground shakes. it is only the ogre.
@ spider | she | forest mine crypt tower |
thanks: she makes you a scarf. it is very strong. | she waves, with six legs.
hits: she bites. it burns. | she hangs you up, for later.
help: white threads fall from the roof. the dragon cannot move his wings. | the spider has been here all day. the dragon is in her web.
after: there are no flies in your house now. you know why. | every winter you find a new scarf at your door.
memory: there is a thread on your coat.
@ ghost | he | bridge chapel crypt tower | hungry hurt
thanks: he says his name. he had forgotten it. | he smiles. you can see the wall through it.
hits: his hand goes through you. it is cold. | he screams, and your hair turns white.
help: a ghost comes through the wall. fire does nothing to him. | it gets cold in the hall. the ghost is here, and the fire goes out.
after: somebody puts flowers on an old grave. | sometimes a cup moves in your house. you say, good morning.
memory: something cold and friendly walks with you.
@ skeleton | he | mine chapel crypt | hungry hurt
thanks: he salutes. a finger falls off. | he gives you his hand. you give it back.
hits: he still has his sword. | he hits you with his own arm.
help: clack, clack, on the stairs. the old soldier has nothing that can burn. | the dragon breathes fire. the skeleton asks, is that all?
after: an old soldier guards your garden. the birds do not come. | something goes clack in your garden at night. you sleep well.
memory: behind you something goes clack.
@ merchant | he | forest bridge chapel crypt |
thanks: half the price for you, he says. for ever. | he writes your name in his good book.
hits: his brother comes. he is very large. | he hits you with the bill.
help: the merchant comes in, and offers the dragon a deal. they shake on it. | who burned my cart? asks the merchant. the dragon looks away.
after: a merchant sells small red dragons, made of wood. | a man with a gold tooth asks for you at every inn.
memory: you smell the merchant's soap on your hands.
@ woman | she | forest bridge chapel |
thanks: she pulls your ear. it means that she likes you. | you are a good child, she says.
hits: she has a stick, and she can use it. | she says one word, and all your teeth hurt.
help: the old woman comes up, and tells the dragon to be ashamed. he is. | sit down, says the old woman. the dragon sits down.
after: the old woman was not surprised. she never is. | on sundays you bring soup to an old woman.
memory: your ear is still warm.
"""
NAMES = {"ogre": ("an ogre", "the ogre"), "woman": ("an old woman", "the old woman")}
ANIMALS = {"wolf"}              # they do not talk, and have no bag

REWARDS = {     # how often; from a friend. A secret takes the whole box.
    "gift": (6, "{he} gives you {gift}. | {he} has something for you. it is {gift}. | on the ground lies {gift}. it is for you."),
    "gold": (4, "{he} gives you a coin. | {he} finds a coin for you."),
    "truth": (3, "now {he} tells you something. {truth} | {he} looks around, and whispers. {truth} | you are good to me, {he} says. {truth}"),
    "heart": (2, "you sleep next to {him}, and feel new. | {he} knows a plant for your wounds."),
}
LOOT = "so now you have {gift}. | you walk on with {gift}."

TROUBLES = """
@ hungry
: {he} has not eaten for days. | {he} looks at your bag, and at you. | {his} belly is louder than the wind.
> give {him} the bread | bread | | use bread, friend, reward
+ one bite, and it is gone. {reward} | half for you, half for {him}. {reward}
> cook for {him} | dwarf | 7 | friend | heart-1
+ stone soup. {he} wants more. {thanks} | you know a soup for bad days. {thanks}
- the soup was too hot. {hits} | {he} does not like onions. {hits}
> look for food | | 11 | friend, reward | heart-1
+ you find an old apple. {reward} | you find a mushroom, and a second one. {reward}
- you come back too late. {hits} | it was the wrong mushroom. {hits}
> say, I have nothing | | | cold
+ {he} nods. {he} has heard that before. | {he} looks after you for a long time.

@ hurt
: {his} leg is bad. | {he} breathes slowly, and does not get up. | there is blood on the ground. it is {his} blood.
> give {him} the potion | potion | | use potion, friend, reward
+ {he} drinks, and stands up. {reward} | the wound closes while you look. {reward}
> carry {him} | fighter | | friend, reward
+ you carry {him} to a dry place. {reward} | {he} is heavy. you do not say so. {reward}
> bind the wound | | 9 | friend, reward | heart-1
+ it was your best shirt. {reward} | a good knot. {reward}
- the knot was too tight. {hits} | you touch the wrong place. {hits}
> say sorry, and go | | | cold
+ sorry helps nobody. | you go. you hear {him} breathe for a long time.

@ lost
: {he} has lost {his} {thing}. | somebody took {his} {thing}. | where is my {thing}? {he} asks.
> give {him} the {thing} | thing | | use thing, friend, reward
+ {he} holds it like a child. {reward} | that is it, {he} says. that is it! {reward}
> promise to find it | missing | | promise
+ you promise. {he} believes you. | you shake hands on it. now you have to.
> look in your pockets | thief | 6 | friend | heart-1
+ there it is. how strange, you say. {thanks} | you find two of them. {thanks}
- {he} sees what else is in there. {hits} | {he} asks how you knew. {hits}
> help {him} look | | 11 | friend, reward | heart-1
+ it lies under a stone. {reward} | {he} was sitting on it. {reward}
- you find a hole. with your foot. | you find a wasp. the wasp finds you.
> say, I saw nothing | | | cold
+ {he} goes on looking. you hear it for a while. | {he} does not ask again.

@ guards
: {he} guards a small box. | nobody may pass. there is a box behind {him}. | {he} sits on a box, and does not get up.
> pay {him} | gold2 | | gold-2, loot
+ {he} counts your gold, and looks away. {loot} | two coins, and the box is open. {loot}
> blow the horn | horn | | loot
+ {he} runs before you have finished. {loot} | {he} thinks the king is coming. {loot}
> open the box | thief | 8 | loot | heart-1
+ now {he} guards a stone. {loot} | two fingers, one breath. {loot}
- {he} feels your hand. {hits} | the box creaks. {hits}
> say the old word | elf | 6 | friend, loot | heart-1
+ {he} has not heard it for a hundred years. {loot} | {he} gets up, and bows. {loot}
- it was the wrong old word. {hits} | {he} hears something about {his} mother. {hits}
> tell {him} a joke | | 12 | friend, loot | heart-1
+ {he} laughs until {he} has to sit down. {loot} | it is an old joke. {he} is older. {loot}
- {he} does not laugh. {hits} | it was a joke about {his} mother. {hits}
> find another way | | | gold-1
+ it takes half a day, and new boots. | you walk around {him}, and around, and around.

@ asleep
: {he} sleeps, and snores a little. | {he} dreams. {his} feet run. | {his} eyes are shut, and {his} bag is open.
> play the lute | lute | | friend, heart+1
+ {he} smiles in {his} sleep. you rest, too. | you play until you are tired. you both sleep well.
> sing very softly | elf | | friend, heart+1
+ {he} dreams of trees now. you dream, too. | it is a song without words. you both sleep well.
> walk on softly | | |
+ you walk on your toes. nobody wakes up. | you hold your breath until the next corner.
> reach into the bag | thief | 5 | loot | heart-1
+ {he} turns over, and you are done. {loot} | in, and out. {loot}
- there is a bell in the bag. {hits} | one eye opens. {hits}
> look in the bag | !thief | 12 | loot | heart-1
+ {he} turns over, and you are done. {loot} | very, very slowly. {loot}
- there is a bell in the bag. {hits} | one eye opens. {hits}
> sleep, too | | 8 | heart+1 | gold-1
+ you lie down next to {him}. it is warm there. | you sleep back to back. nobody comes.
- when you wake up, your purse is lighter. | {he} is gone, and so is a coin.
> give {him} a blanket | | 6 | friend | heart-1
+ {he} wakes up, and is warm. {thanks} | nobody ever did that for {him}. {thanks}
- {he} wakes up, and sees only a hand. {hits} | it was a bad moment. {hits}

@ afraid
: {he} has seen the dragon. | {he} shakes, and looks at the sky. | {he} smells of smoke.
> give {him} the torch | torch | | use torch, friend, reward
+ now {he} has a light. that helps. {reward} | {he} holds it, and stops shaking. {reward}
> say, I will stop him | fighter | | friend, reward
+ {he} looks at you, and stops shaking. {reward} | you say it as if it were easy. {reward}
> sit with {him} | | 9 | friend, reward | cold
+ you sit there until it is dark. {reward} | you talk about your home. {reward}
- {he} hears wings, and is gone. | you say the wrong thing. {he} runs away.
> ask what {he} saw | !knows | 12 | knows | heart-1
+ {he} tells you. {truth} | nobody believes me, {he} says. {truth}
- {he} screams. you fall over your own feet. | not that word! {hits}
> laugh | | | cold
+ you laugh. {he} does not. | you laugh, and a stone falls somewhere.
"""

# With anybody who is awake
ALWAYS = """
@ always
: -
> fight {him} | foe | fight who | gold+1, cold |
+ {the} lies still. you find a coin. you do not feel well. | it is over. there is a coin, and you do not want it.
- you run until you hear nothing. | you run. {he} does not follow.
> sneak past {him} | | 10 | | heart-1
+ {he} looks the other way, just long enough. | you go around {him}, slowly.
- a stone rolls. {hits} | you step on {his} foot. {hits}
"""

# You found what you had promised to find.
RETURN = """
@ return
: {the} comes after you. | somebody pulls at your coat. it is {the}. | wait! calls {the}. // did you find my {thing}? | it is about the {thing}. | {he} looks at your bag, and then at you.
> give {him} the {thing} | | | use thing, friend, reward
+ {he} knew it. {reward} | you kept your word. {reward}
> say, I have nothing | | 10 | cold | heart-1, cold
+ {he} believes you. that is the worst part. | {he} nods. your bag feels heavy.
- it falls out of your bag. {hits} | {he} can see it from there. {hits}
> sell it to {him} | | 8 | gold+2, use thing | cold
+ {he} pays for {his} own {thing}. you look at your feet. | two coins. {he} thanks you, too. that hurts.
- my own {thing}? {he} says, and goes away. | {he} has no gold, and now no friend.
"""

COLD = "somebody still waits for you on that road. | sometimes you dream of a road, and somebody who calls."
BROKEN = "you never found that {thing}. you promised. | sometimes you still look for that {thing}."

MEMORIES = {
    "cold": "you still think of somebody you left behind. | nobody calls for help here. you listen for it.",
    "seeks": "you look behind a stone. no {thing}. | you ask a bird about the {thing}.",
    "owes": "the {thing} in your bag is not yours.",
}
