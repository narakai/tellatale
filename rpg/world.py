"""The world of the second tale: who, where, what, and every line the old man says.

An event:
    @ name | places | when it may happen
    : what he says first
    > the choice | who may take it | roll needed | if it goes well | if it goes badly
    + what he says when it goes well
    - what he says when it goes badly

What he says: "a | b // c | d" is any of the first and then any of the second.

When it may happen: `!knows`, `!met` (the suspect), `inside` (the tower's door is behind you).
Who may take it: an item, a hero, `knows` (the secret), `goldN`, `deed:x`, `friend`
(any); "!" in front: not.
The roll: a number to reach with a 20-sided die; empty: no roll; `fight x`: a fight decides.
What happens: heart+1, gold-2, use x, gift (one of the items named there), deed x, knows, go x,
hurt / trust / asleep (the dragon), end x.

Blanks: {hero} {lost} {suspect} {gift}; those for people are in people.py. All text is lower case except the word I, as on the NES.
"""

HEROES = {      # hearts, what is added in a fight
    "fighter": (6, 3),
    "elf": (6, 2),
    "dwarf": (6, 2),
    "thief": (5, 1),
}
ITEMS = {       # as he says it when you find one
    "torch": "a torch", "rope": "a rope", "dagger": "a silver dagger", "key": "an old key",
    "potion": "a potion", "bread": "some bread", "map": "a map", "lute": "a lute",
    "shield": "a shield", "ring": "a ring", "letter": "a letter", "horn": "a horn",
}
START = {"fighter": "bread", "elf": "bread", "dwarf": "torch", "thief": "rope"}
LOST = {"bell": "the bell", "crown": "the crown", "child": "the child"}
SUSPECTS = {"witch": "the witch", "king": "the dead king", "innkeeper": "the innkeeper"}
SECRETS = ("below", "tricked", "willing")

FOES = {        # hearts, roll needed to hit it, what it fears
    "goblin": (2, 9, "horn"),
    "wolf": (2, 11, "torch"),
    "skeleton": (2, 10, "shield"),
    "ogre": (3, 11, "rope"),
    "spider": (2, 11, "torch"),
    "ghost": (2, 12, "dagger"),
}
TRICKS = {"fighter": "swing with all I have", "elf": "shoot an arrow", "dwarf": "throw my hammer", "thief": "stab from behind"}

# Fights are the program's business: short fixed lines, no waiting.
FIGHT = {
    "hit": "you hit the {foe}.", "hard": "a great blow! the {foe} shakes.", "miss": "you miss.",
    "hurt": "the {foe} hits you.", "safe": "the {foe} misses.", "guard": "you hold. now you see an opening.",
    "fear": "the {foe} fears the {item}!", "drink": "you drink the potion. better.",
    "stay": "you cannot get away.", "won": "the {foe} is down.", "away": "you get away.",
}

OPENING = {     # four boxes before the first step
    "tale": "sit down. I know a long one. | listen. this one is true. | ah, a new face. put your bag down. // it starts with a dragon. a red one. | there is a dragon in it, and there is you. | there is a dragon in it, a crypt, and bad soup.",
    "theft": "{theft}",
    "blame": "they say {suspect} sent the dragon. | and everybody says, it was {suspect}. | who called him? {suspect}, they say. // people say many things. | of course they do. | nobody has asked.",
    "you": "{you}",
}
THEFT = {
    "bell": "one night he took the bell from the village. | the village had a bell, and then he came. // nobody slept well after that. | now nobody knows when it is time for dinner.",
    "crown": "one night he took the crown. | there was a crown in the big house, and then he came. // the queen has worn a hat since then. | the queen says her head is cold.",
    "child": "one night a child was gone. | there was a child who feared nothing. then he came. // there was a red scale on the bed. | the window was open.",
}
YOU = {
    "fighter": "you are a fighter. // you had a sword and no plan. so they asked you. | you said yes before they had finished.",
    "elf": "you are an elf. // you talk to trees. they had nobody else to ask. | you were only there for the music. they asked you.",
    "dwarf": "you are a dwarf. // small, but nobody said so twice. so they asked you. | you wanted to go home. it was on the way, they said.",
    "thief": "you are a thief. // it was this, or the jail. so you said yes. | they asked you, because you were already in the house.",
}

EVENTS = """
@ ashes | forest
: the trees are black here. | a circle of ash, as wide as a house. | here a farm burned down. // the stones are still warm. | he slept here, and not long ago. | nothing sings.
> look in the ashes | | 9 | gift torch horn shield | heart-1
+ under the ash you find {gift}. it is still warm. | you dig with your boots. there is {gift}.
- you find an ember. with your hand. | the ash was still on fire, lower down.
> feel the stones | dwarf | | gift shield horn key
+ one stone is colder than the others. under it is {gift}. | you knock on every stone. one is hollow. in it is {gift}.
> read the claw marks | elf | | knows
+ you know this writing. {truth} | he writes like a child. {truth}
> follow the smoke | | 12 | gold+2 | heart-1
+ a burnt cart, and nobody near it. you take the gold. | it leads to a chest without a lid. there is gold in it.
- the smoke follows you. you cough all day. | the smoke goes over a hole. you do not.
> walk on quickly | | |
+ a shadow goes over you, and does not stop. | you do not look up. that was clever.

@ broken bridge | bridge
: the bridge is broken in the middle. | half a bridge. the other half went down the river. | here was a bridge, last spring. // the river is far below, and loud. | on the other side a bird waits. | somebody has written, sorry.
> use the rope | rope | |
+ you throw the rope, and it holds. you do not look down. | the rope sings, but it holds. you are across.
> put a tree across | fighter | 6 | | heart-1
+ one tree, one push. now it is a bridge again. | the tree falls where you want it. they always do.
- the tree goes in. you nearly go with it. | the tree falls on your side. on you, nearly.
> jump | | 12 | | heart-1
+ you fly. it is a short flight, but a good one. | you jump, and the bird is surprised.
- you land with half of you. the other half is wet. | you jump well. the bridge was longer.
> climb down | | 10 | gift dagger ring | heart-1
+ between the rocks lies {gift}. the river must have brought it. | halfway down you find {gift}. somebody else fell here.
- the rocks are wet. you go down faster than you wanted. | you go down with your hands, and then without.
> build a raft | | 9 | | heart-1
+ four logs, and your belt. it is not pretty, but it swims. | the river takes you a little too far, but to the right side.
- in the middle you have two rafts, and a foot on each. | the raft gets across. you do not, at first.
> go the long way | | | gold-1
+ it takes a day. a man sells you a very bad dinner. | you walk to the next bridge. they want a coin there.

@ dark mine | mine
: the mine is dark. | the last lamp is behind you. | the mine goes down, and then down more. // something drips. it is not only water. | from here on you have your ears. | somebody left his boots here.
> light the torch | torch | | gift dagger key ring
+ the light shows bones, and {gift} in a dead hand. | now you see too much. but there is {gift}, too.
> feel the wall | dwarf | | gift key ring
+ stone talks to you. left, it says. and there, in a crack, is {gift}. | good old stone. your fingers find the way, and {gift}.
> follow the water | | 10 | | heart-1
+ water knows the way out. you come up, wet and happy. | you walk in the water until you see the sky in it.
- water knows the way down, too. | the water goes through a hole. you do not fit.
> go on in the dark | | 12 | gold+1 | heart-1
+ forty steps, and light. there is gold in your shoe. do not ask me how. | you fall over something. it is gold. a small piece.
- you find the wall. with your head. | there was one more step. there always is.
> call out | | 11 | | heart-1
+ an old miner answers. he walks you out, and asks for news. | who is there? says a miner. nobody asked him that for years.
- something answers. you run. | you call, and the roof comes down a little.

@ chapel door | chapel
: the chapel door is locked. | a big door, and a small lock. | the bell tower is empty, and the door is shut. // behind it, something hums. | there is light under it. | somebody has scratched a dragon into the wood.
> use the key | key | | gift dagger letter lute
+ the key turns as if it had waited. inside lies {gift}. | it fits. on the altar lies {gift}, and no dust.
> pick the lock | thief | 5 | gift dagger letter lute | heart-1
+ click. you were always good with doors. inside lies {gift}. | it takes you as long as a sneeze. there is {gift}.
- click. and then a needle. an old trick. | the lock bites. somebody made it for people like you.
> break the door | fighter | 7 | gift dagger potion lute | heart-1
+ it was a good door. inside lies {gift}. | you knock once, with your shoulder. behind it is {gift}.
- it is still a good door. | the door does not break. something in you does.
> climb in | | 11 | gift dagger potion lute | heart-1
+ through the window, over a saint. inside lies {gift}. | you come in by the roof, like the rain. you find {gift}.
- the saint falls. you are under him. | the window is small, and you had dinner.
> knock | | 13 | heart+1 |
+ an old priest opens. he has soup. you stay a while. | come in, says a voice. there is a fire, and a chair.
- the humming stops. nobody comes. | you knock. something knocks back. you leave it.
> look at the graves | | 10 | gold+1 | heart-1
+ a name you know, and a coin for the dead. he says you can have it. | you put a flower back. under it is a coin.
- one of them is open. you find it with your foot. | the grass is wet. a stone angel stops you, with his elbow.
> leave it shut | | |
+ some doors are shut for a reason. you never learn this one. | you walk away. behind you, the humming sounds happy.

@ suspect | chapel crypt | !met
: {suspect} waits for you, alone. | there sits {suspect}. | behind a candle you see {suspect}. // so, they sent you to kill him. | everybody says I did it. what do you say? | do you believe them, too?
> show the letter | letter | | deed suspect, deed met
+ {suspect} reads it, and is quiet. I will be there, at the end. | {suspect} reads it twice. so somebody knows, at last.
> listen | | 9 | knows, deed met, deed suspect | deed met
+ you listen for a long time. {truth} | at last somebody listens. {truth}
- you listen, but you hear only half of it. the wrong half. | it is a long tale. you are tired. you miss the end.
> say, you lie | | 13 | gift letter ring potion, deed met | heart-1, deed met
+ {suspect} looks down, and gives you {gift}. then you are alone. | take this, says {suspect}, and go. it is {gift}.
- that was a mistake. you wake up much later, and it hurts. | {suspect} does not like that word. you learn it.
> ask for proof | | 11 | deed suspect, deed met | deed met
+ {suspect} shows you an empty purse. does that look like a dragon's friend? | {suspect} shows you a burned hand. he did this. to me.
- proof? says {suspect}. go up, and ask him. | {suspect} laughs. proof is for people with time.
> walk away | | | deed met
+ you say nothing. {suspect} says, I thought so. | you go. {suspect} blows out the candle.

@ pit | crypt
: the floor is gone. | one more step, and there would be no more steps. | the tunnel stops, and a hole begins. // far down there is a small light. | you drop a stone. you hear nothing. | cold air comes up. it smells of time.
> use the rope | rope | | gift lute potion letter
+ you go down, and up again. now you have {gift}. | at the end of the rope there is {gift}. what luck.
> find a ledge | dwarf | | gift lute potion letter
+ there is always a ledge. on it lies {gift}. | your people cut this stone. they left a path, and {gift}.
> climb down | | 12 | gift lute potion letter | heart-1
+ down there somebody left {gift}, and a candle for you. | you climb down to the light. it shines on {gift}.
- the way down is short. the way up is long. | the wall is old. a piece of it comes with you.
> jump over | | 11 | | heart-1
+ you jump, and you do not think about it until later. | you are across. your heart comes after you.
- nearly. nearly is a bad word here. | you get the edge with your fingers, and with your chin.
> wait for your eyes | | 9 | gold+1 | heart-1
+ slowly you see a narrow bridge. somebody lost a coin on it. | in the dark there is a plank, and on it a coin.
- slowly you see that the edge is moving. | you wait. something down there waits, too.
> go around | | 8 | | heart-1
+ you keep to the wall, and count your steps. there are nineteen. | there is just enough floor for one. you are one.
- the wall ends before the pit does. | your bag wants to go down. you go with it, a little.

@ tower door | tower
: the tower. its door is as high as a tree. | here it is. black stone, up to the clouds. | the road ends at a tower. // something breathes behind it. | one red scale lies on the steps. | nobody has cut the grass here.
> use the key | key | |
+ the key fits. of course it does. somebody wanted you to come. | the old key turns. the door opens without a sound.
> pick the lock | thief | |
+ a lock this big? you could sleep in it. it opens. | you put your whole arm in the lock. click.
> climb the wall | | 12 | gold+1 | heart-1
+ up, by the window. in a nest you find a coin. | you climb like a goat. there is a coin on the window.
- you are halfway up. then you are not. | the wall is wet. you are down again, very quickly.
> push | | 10 | | heart-1
+ it was open. it was open all the time. | you push with all you have, and fall in.
- the door pushes back. | it opens to the other side. your shoulder knows it first.
> knock | | 11 | trust | heart-1
+ it is open, says a deep voice. wipe your feet. | you knock. somebody up there laughs. come in, then.
- you knock, and the door falls on you. | you knock. a pot of hot water comes down.

@ last fire | tower | inside
: one room before the top. | under the roof somebody left a fire. | the stairs stop at a small room. // it is warm in here. you sit down. | above you, something turns over in its sleep. | you could rest here. or not.
> drink the potion | potion | | use potion, heart+2
+ it tastes of grass. you feel new. | it burns, and then it does not. your hands are steady.
> look at the walls | | 9 | knows |
+ somebody drew on them, with a claw. {truth} | there are pictures here, very old ones. {truth}
- pictures. a dragon, a door, a hand. you do not understand them. | it is too dark to see much. you see teeth.
> sleep a little | | 7 | heart+1 | heart-1
+ you sleep, and nobody eats you. a good night. | you dream of home. you wake up, and you are well.
- you dream of fire. it is not a dream. | you sleep too near to the fire.
> go up now | | |
+ you do not wait. it is easier when you do not think. | you count the steps. at ninety you stop counting.
"""

FORK = """
@ fork | fork
: the road splits. | here the road cannot decide. | you come to an old sign. // left, a bridge. right, an old mine. | you hear a river, and you smell a mine. | a bridge, or a mine?
> look at the map | map | | go bridge, gold+1, heart+1
+ the map shows a third way, by an inn. you sleep well, and reach the bridge. | there is an inn on the map. good beds. then you see the bridge.
> take the bridge | | | go bridge
+ left, then. you can hear the river. | you go left. the air is wet, and the road goes down.
> take the mine | | | go mine
+ right, then. the air is cold, and smells of iron. | you go right. the road goes into the hill, and so do you.
"""

# The last three rounds. He is always the same dragon; why he is here is not.
DRAGON = """
@ fire | top
: the red dragon fills the hall. | he is bigger than the tale said. | there he lies, red from wall to wall. // {lost} is under his wing. he breathes in. | his mouth opens, and it is full of light. | it gets very warm.
> hold up the shield | shield | |
+ the fire goes left and right of you. the shield is red, and so are you. | the shield sings in the fire. you stand behind it, and you stay.
> stand in the fire | fighter | 8 | hurt | heart-1
+ you walk through it. he has never seen that. you hit him, once. | your beard burns. you hit him all the same.
- you walk into it. halfway is far enough. | you stand. your cloak does not.
> slip under his wing | thief | 8 | trust | heart-1
+ you are gone. then you are next to his ear. good evening, you say. | he looks for you. here, you say, behind him. he likes that.
- his wing is quicker than it looks. | it is dark under there, and he sits down.
> break a pillar | dwarf | 8 | hurt | heart-1
+ you know which stone to hit. the roof comes down on him, a little. | one blow, and the pillar goes. it goes on his tail.
- you know which stone to hit. it knows you, too. | the pillar is good work. your hammer jumps back.
> call his name | elf | 8 | trust | heart-1
+ it is an old name. the fire stops. nobody has said it for years. | you say it as his mother did. he shuts his mouth.
- it is an old name. you say it badly. | that was his brother's name. he did not like him.
> hide behind a stone | | 9 | | heart-1
+ the stone glows, and you do not. | the fire goes by. it takes your hat.
- the stone was not big enough. | the stone gets hot, too. nobody told you that.
> run at him | | 14 | hurt | heart-1
+ you are quicker than fire. once in your life. you cut him. | you run in under the fire, and hit the first red thing.
- fire is quicker. | you run. it is a good plan, but it is a short one.

@ word | top
: little {hero}, he says, they all come to kill me. | he looks at you for a long time. | the smoke goes up, and there are his eyes. // well? he asks. | most people scream now, he says. | speak, then. once.
> say, I know why | knows | | trust, trust
+ he shuts his mouth, and the fire goes out. at last, he says, somebody asked. | you tell him what you know. he puts his head on the floor, like a dog.
> use the dagger | dagger | 9 | hurt, hurt | heart-1
+ one scale is loose. the silver finds it. he roars, and the tower shakes. | the dagger is small. it goes in where he is small, too.
- he sees the silver, and moves. his tail does the rest. | the dagger finds a scale, and the scale is harder.
> play the lute | lute | 8 | asleep | heart-1
+ his eyes close. one, then the other. he sleeps like a cat. | you play what your mother played. he snores by the second verse.
- not that song, he says. anything but that song. | a string breaks. so does his patience.
> offer him the ring | ring | | use ring, end trade
+ gold! he says, like a child. it is small, and he likes small things. | he puts it on one claw, and looks at it from all sides.
> ask him why | !knows | 12 | trust, knows | heart-1
+ he sits down, and the floor shakes. {truth} | why? he says. nobody asks me that. {truth}
- you ask badly. he answers with fire. | why not? he says. that was the wrong question.
> strike | | 12 | hurt | heart-1
+ you hit him. not much, but he feels it. | he looks at the cut, and then at you. well, he says.
- you hit a scale. it is like hitting a wall. the wall hits you. | he lifts one claw, and you are on the other side of the hall.
> tell him a story | | 13 | trust | heart-1
+ you tell him this one. how does it end? he asks. he really wants to know. | you tell him about a bird and a well. he laughs smoke.
- he has heard it. | you forget the end. he does not like that.

@ end | top
: the hall shakes. | stones fall, and the wind comes in. | he is tired. you are tired. // now it is you or him. or both of you. | one more thing, and it is over. | you look at {lost}, and he looks at you.
> help the dragon | trust | 5 | end friend | heart-1, end home
+ you put your weapon down, and stand next to him. | you hold the wall with him. he did not expect that.
- you stand next to him, and the roof comes down between you. | you want to help. the floor has other plans.
> call for help | friend | 6 | end friend | heart-1, end home
+ {help}
- {the} comes, takes your sleeve, and pulls you out. | {the} is cleverer than you, and takes you home.
> blow the horn | horn | 9 | end slain | heart-1, end home
+ all the hills answer. he looks up, and that is all you need. | the horn is so loud that the roof falls. it falls on him.
- the horn breaks. it is very quiet then. | you blow, and he blows, too. he is better at it.
> take it while he sleeps | asleep | 4 | end stolen | heart-1, end home
+ on your toes, past the big nose. he smiles in his sleep. | he turns over, and his wing is up. now, you think. now.
- a stone falls. one eye opens. you run, and your hands are empty. | the third step creaks. it had to be the third step.
> take it and run | !asleep | 14 | end stolen | heart-1, end home
+ you take {lost}, and you are on the stairs before he turns. | he breathes in, and you are gone, and so is {lost}.
- he turns. you run, and your hands are empty. | you nearly have it. then you have only your legs.
> the last blow | | 17 | end slain | heart-1, end home
+ you shut your eyes, and hit. when you open them, it is over. | one blow, with everything you have. he looks surprised.
- you shut your eyes, and hit nothing. when you wake, you are outside. | your arm is too tired. the wind of his wings throws you out.
> bow, and go home | | | end home
+ you bow. he bows, too. nobody will believe that. | good night, you say. good night, he says. and you go.
"""

TRUTH = {
    "below": "something worse sleeps under the tower. he keeps it in. | he sits on a door. what is under it must not wake up.",
    "tricked": "somebody lied to him. he thinks {lost} is his. | they told him {lost} was a gift. he said thank you.",
    "willing": "{lost} wanted to go with him. nobody asked why. | he did not take {lost}. {lost} came to him.",
}
KNOWN = "it is what you heard before. so it is true. | you know that already. now you are sure."

ENDS = {
    ("slain", "below"): "the dragon is dead. then the floor opens. something under it says, thank you. | he falls, and it is quiet. then something knocks, from below.",
    ("slain", "tricked"): "the dragon is dead. you bring {lost} home. {suspect} claps the loudest. | you bring {lost} home. he only wanted to keep a gift. you do not tell them.",
    ("slain", "willing"): "the dragon is dead. you bring {lost} home. {lost} does not thank you. | they dance for three days. {lost} is not at the dance.",
    ("friend", "below"): "you hold the door shut together, until it is quiet below. he says, same time next year? | now two of you know about the door. you come up on sundays, and hold it with him.",
    ("friend", "tricked"): "he is ashamed. he gives {lost} back. then he flies off, to talk to {suspect}. | so it was a lie, he says. he carries you home, and {lost}, too.",
    ("friend", "willing"): "so {lost} stays with him. you go home, and say, I found nothing. you smile. | {lost} is happy here. you drink tea, all of you. then you go home, and say nothing.",
    ("trade", "below"): "a fair trade. you go home with {lost}. at night the floor hums. he must be busy. | go quickly, he says, and gives you {lost}. I have to sit on this door.",
    ("trade", "tricked"): "a fair trade. {lost} was never mine? he says. then keep the change. | so this ring is really mine? he asks. nobody lies this time.",
    ("trade", "willing"): "a fair trade, he says. but {lost} looks back at him, all the way down. | you have {lost}, and he has a ring. all three of you are a little sad.",
    ("stolen", "below"): "you bring {lost} home. he comes after you. and nobody holds the door now. | you run home with {lost}. behind you the tower falls, and something gets up.",
    ("stolen", "tricked"): "you bring {lost} home. he comes to ask for it. he is very polite, and very big. | {lost} is home again. a gift is a gift, says a voice above the village.",
    ("stolen", "willing"): "you bring {lost} home. next morning, {lost} is gone again. there is a red scale. | you bring {lost} home. they lock the door now. it does not help.",
    ("home", "below"): "you come home with empty hands. but the ground is quiet, and nobody knows why. | nobody asks you to sit with them. but the floor stays where it is. you know who does that.",
    ("home", "tricked"): "you come home with empty hands. {suspect} buys you a drink. you do not like the smile. | you come home without {lost}. he still thinks it was a gift.",
    ("home", "willing"): "you come home with empty hands. sometimes, at night, you hear {lost} laugh. | you come home alone. {lost} is where {lost} wants to be. you think so.",
    ("dead", "below"): "and there it ends. no, wait. I tell it wrong. sit down. again. | that was you. he is still up there, on his door. shall I start again?",
    ("dead", "tricked"): "and that was that. a good {hero}, and a bad day. shall I start again? | they sing a song about you. it is short. shall I start again?",
    ("dead", "willing"): "they put up a stone for you. the name is wrong. shall I start again? | {lost} puts a flower on your grave. shall I start again?",
}

# What you did on the way comes back once more: one of those that are true.
AFTER = {         # friends: see people.py
    "suspect": "and {suspect}? people say good morning now. it is a start. | {suspect} sends you a cake every year. it is a bad cake.",
}
NOTHING = "that is all of it. my soup is cold now. | and that is how it was. who pays for the beer?"

# Now and then something you did, or have, or are, comes to his mind before he goes on.
MEMORIES = {
    "deed:suspect": "you think of {suspect}, all alone. | so it was not {suspect}. nobody will like that.",
    "hurt": "you are tired, and it hurts. | you walk slowly now. | there is blood in your boot.",
    "below": "under your feet something hums. | you walk softly. you know what sleeps down there.",
    "tricked": "you think of the lie, and who told it.",
    "willing": "perhaps {lost} is happy. you do not say it.",
    "fighter": "your sword is heavy today. | you go first. you always do.",
    "elf": "the wind tells you something. it is only the wind. | you hear a mouse, and what it thinks.",
    "dwarf": "there are leaves in your beard. | everything here was built for tall people.",
    "thief": "your hands are in your pockets. your own. | you count the doors. you always do.",
    "torch": "your torch smokes.",
    "rope": "the rope is heavy on your back.",
    "bread": "your bag smells of bread.",
    "lute": "the lute hums when you walk.",
    "horn": "the horn hits your knee at every step.",
    "shield": "it rains on your shield, or something does.",
}

STEPS = ["forest", "forest", "fork", "path", "chapel", "chapel", "crypt", "crypt", "tower", "tower"]
