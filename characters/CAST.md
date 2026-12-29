# Character relationships and story notes (from 11 four-panel comics)

> VOICEVOX の声：れんれん=白上虎太郎（ふつう）／あいあい=雨晴はう／ララ=もち子さん（セクシー／あん子）／こころん=猫使ビィ（おちつき）／しゅむ=玄野武宏（ノーマル）。変えるときは `voice.py` の VOICES。

The four characters share one world. Before making a new short, check how each one talks and behaves here.

## Voice and personality (set by the user — this takes priority over anything read from the comics)
| Character | Voice | Personality and relationships |
|---|---|---|
| **Renren-kun** | **Bright, full of energy, dependable** | Reliable and upbeat, **but hopeless at romance** (flustered around Aiai-chan) |
| **Aiai-chan** | **Cute** | **Loves housework and cooking. Has feelings for Renren-kun** |
| **Lala-chan** | **Sexy big-sister voice** | **Amused by the romance between Renren-kun and Aiai-chan** and enjoys stirring it up |
| **Kokoron-kun** | **Gentle and heartwarming** | **A soothing presence: just being near him warms your heart** |
| **Shumu-kun** (human boy) | **Bright and kind** | **Cheerful and gentle; friendly with everyone. Renren-kun's best friend** (calls him 「れんれん」; cheers him on and backs him up, including with Aiai-chan). **Friends with Aiai-chan** (calls her 「あいあいちゃん」). **Also friends with Lala-chan and Kokoron-kun** (calls them 「ララちゃん」「こころんくん」) — ask the user before inventing any |

The core of every story: Renren-kun and Aiai-chan like each other, but he's bad at romance, so it never moves forward. Lala-chan watches with amusement and stirs things up, and Kokoron-kun keeps everyone calm and warm.

## Details read from the comics

| Character | Personality | Way of speaking (Japanese tone) | Frequent expressions and actions |
|---|---|---|---|
| **Renren-kun** (Shiba Inu) | Bright, energetic and dependable, **but bad at romance**. **Has a crush on Aiai-chan** (and she likes him too). Simple-minded: one word from her gets him fired up. Works an office job. | Says "boku" (casual "I"); casual, often stammers ("a, uh…") | Sweating, blushing, fists clenched in front of his chest, open-mouthed smile, wagging tail, throwing himself into a deep bow to apologize |
| **Aiai-chan** (white bunny) | Cute. **Loves housework and cooking. Has feelings for Renren-kun.** Kind and supportive. Likes sweets and is on a diet. Gives Renren-kun encouragement and energy. | Gentle and friendly | Open-mouthed smile with closed eyes, holding a high five, crying while eating cake |
| **Lala-chan** (imp bunny) | Sexy big sister. **Amused by Renren-kun and Aiai-chan's romance.** Mischievous, teases Renren-kun, and enjoys **sweet-talking Aiai-chan into temptation**. Proud of her "demon-world grit". Goes on shopping sprees. | Speaks in a playful, feminine "the clever girl never wastes money, darling" tone; teasing "fufu~♡" | **Smug half-lidded eyes**, hand on hip, whispering in someone's ear, arms crossed, sparkly eyes |
| **Kokoron-kun** (penguin) | **The comforting one: being near him warms your heart.** Gentle voice. Warm to the touch, so everyone hugs him. Loves second naps. When everyone's down, he dances "puru-puru" to cheer them up. | Slow and drawn out ("minna~a", "~dayo-o") | Calm closed eyes, smiling with flippers spread, wobbling dance, glowing with a warm aura |

## Common settings
- Seasons and places: snowy park, park at dusk, futon in a tatami room, convenience store, café table, stage (wings and curtain), office at night
- Recurring props: candy, cake, milk carton, bow tie (Renren-kun on stage), smartphone chat, laptop
- Visual effects (not built yet): sweat drop, blush lines ///, sparkles, hearts, "Zzz", glowing aura, puff of breath

## Expressions available in 3D
`expression`: normal / happy (∩∩) / wink / smug (half-lidded, Renren-kun and the bunnies) / talk (Aiai-chan, Lala-chan) / sleepy (Kokoron-kun)
`mouth_open`: open-mouthed smile (Renren-kun, Aiai-chan, Lala-chan). With `expression="happy"` it becomes the comics' classic "∩∩ + open mouth" smile.

- **輪郭線**：イラストに合わせて太め・こげ茶（renderer.draw_outline、画面の高さ/140 px）。
