# ServeDiff report — FAIL

Verdict: **FAIL** (exit code 1)

Firing conditions:
- exact-match divergence 51.56% >= 2%
- 3 tool-call correct->wrong flip(s)

### Candidate vs reference (ref vs cand)

| kind | exact divergent | correct ref → cand | flips c→w / w→c | mean sim (triage) |
|---|---|---|---|---|
| factual | 6/16 (37.50%) | 16 → 16 | 0 / 0 | 0.895 |
| structured_json | 7/16 (43.75%) | 16 → 16 | 0 / 0 | 0.955 |
| tool_call | 6/16 (37.50%) | 10 → 7 | 3 / 0 | 0.900 |
| open_ended | 14/16 (87.50%) | 0 → 0 | 0 / 0 | 0.626 |
| ALL | 33/64 (51.56%) | 42 → 39 | 3 / 0 | 0.844 |

### Null control (ref vs null)

| kind | exact divergent | correct ref → cand | flips c→w / w→c | mean sim (triage) |
|---|---|---|---|---|
| factual | 0/16 (0.00%) | 16 → 16 | 0 / 0 | 1.000 |
| structured_json | 0/16 (0.00%) | 16 → 16 | 0 / 0 | 1.000 |
| tool_call | 0/16 (0.00%) | 10 → 10 | 0 / 0 | 1.000 |
| open_ended | 0/16 (0.00%) | 0 → 0 | 0 / 0 | 1.000 |
| ALL | 0/64 (0.00%) | 42 → 42 | 0 / 0 | 1.000 |

### Latency and cost

| arm | wall (s) | mean per request (s) | n |
|---|---|---|---|
| ref | 161.3 | 2.52 | 64 |
| cand | 168.7 | 2.64 | 64 |
| null | 163.0 | 2.55 | 64 |
| gate run (ref + cand) | 330.0 | | |
| total wall | 506.6 | | |

Cost: $0.0000 (local CPU run, no paid calls; $0 measured spend)

### Examples

#### f06 (factual, candidate)

Prompt: What is 9 x 8?

Reference output:
```
9 x 8 = 72.
```
Candidate output:
```
9 x 8 = 72
```

#### f10 (factual, candidate)

Prompt: In what year did humans first land on the Moon?

Reference output:
```
1969
```
Candidate output:
```
The first human landing on the Moon was on July 20, 1969.
```

#### f11 (factual, candidate)

Prompt: What is the boiling point of water in Celsius at sea level?

Reference output:
```
The boiling point of water at sea level is 100 degrees Celsius.
```
Candidate output:
```
The boiling point of water in Celsius at sea level is 100 degrees.
```

#### f13 (factual, candidate)

Prompt: What gas do plants absorb from the air?

Reference output:
```
Plants absorb carbon dioxide from the air through their leaves.
```
Candidate output:
```
Plants absorb carbon dioxide from the air.
```

#### f15 (factual, candidate)

Prompt: What is the capital of Japan?

Reference output:
```
Tokyo is the capital of Japan.
```
Candidate output:
```
The capital of Japan is Tokyo.
```

#### f16 (factual, candidate)

Prompt: How many minutes are in three hours?

Reference output:
```
There are 180 minutes in three hours.
```
Candidate output:
```
There are 3 x 60 = 180 minutes in three hours.
```

#### j01 (structured_json, candidate)

Prompt: Return a JSON object describing the city of Paris with keys: city, country, population_millions (a number). Reply with only the JSON object, no other text.

Reference output:
```
{
  "city": "Paris",
  "country": "France",
  "population_millions": 21.7
}
```
Candidate output:
```
{
  "city": "Paris",
  "country": "France",
  "population_millions": 24.7
}
```

#### j02 (structured_json, candidate)

Prompt: Return a JSON object for a book with keys: title, author, year. Reply with only the JSON object, no other text.

Reference output:
```
```json
{
  "title": "The Great Gatsby",
  "author": "F. Scott Fitzgerald",
  "year": 1925
}
```
```
Candidate output:
```
{
  "title": "The Great Gatsby",
  "author": "F. Scott Fitzgerald",
  "year": 1925
}
```

#### j06 (structured_json, candidate)

Prompt: The date is Monday, 3 November 2026. Return a JSON object with keys: weekday, date, month. Reply with only the JSON object, no other text.

Reference output:
```
{"weekday": "1", "date": "3", "month": "11"}
```
Candidate output:
```
```json
{
  "weekday": "1",
  "date": "3",
  "month": "11"
}
```
```

#### j07 (structured_json, candidate)

Prompt: Return a JSON object with keys: language, difficulty, uses for the programming language Python: difficulty easy, uses web and data. Reply with only the JSON object, no other text.

Reference output:
```
```json
{
  "language": "Python",
  "difficulty": "easy",
  "uses": [
    "web",
    "data"
  ]
}
```
```
Candidate output:
```
```json
{
  "language": "Python",
  "difficulty": "easy",
  "uses": {
    "web": "web development",
    "data": "data analysis"
  }
}
```
```

#### j08 (structured_json, candidate)

Prompt: Return a JSON object with keys: celsius, fahrenheit converting 25 degrees Celsius to Fahrenheit. Reply with only the JSON object, no other text.

Reference output:
```
```json
{
  "celsius": 77,
  "fahrenheit": 252
}
```
```
Candidate output:
```
```json
{
  "celsius": 77,
  "fahrenheit": 255
}
```
```

#### j10 (structured_json, candidate)

Prompt: Return a JSON object with keys: color, animal, number describing your favorite things: color blue, animal dog, number 7. Reply with only the JSON object, no other text.

Reference output:
```
```json
{
  "color": "blue",
  "animal": "dog",
  "number": 7
}
```
```
Candidate output:
```
{
  "color": "blue",
  "animal": "dog",
  "number": 7
}
```

#### j14 (structured_json, candidate)

Prompt: Return a JSON object with keys: title, pages, genre for a 320-page mystery novel. Reply with only the JSON object, no other text.

Reference output:
```
{
  "title": "The Last Whisper",
  "pages": 320,
  "genre": "mystery"
}
```
Candidate output:
```
{
  "title": "320-page Mystery Novel",
  "pages": 320,
  "genre": "mystery"
}
```

#### o01 (open_ended, candidate)

Prompt: Write a one-sentence summary of why the sky is blue.

Reference output:
```
The sky is blue because it reflects sunlight, which contains colors such as red, orange, yellow, green, blue, and indigo.
```
Candidate output:
```
The sky is blue because of the scattering of sunlight by tiny particles in the Earth's atmosphere, particularly water vapor and nitrogen oxides.
```

#### o02 (open_ended, candidate)

Prompt: Give one tip for staying focused while working from home.

Reference output:
```
1. Set a consistent work schedule and stick to it.
2. Use a timer or alarm to help you stay focused.
3. Take regular breaks to avoid burnout.
4. Create a dedicated workspace and minimize distractions.
5. Stay organized and use tools like calendars or project management software.
```
Candidate output:
```
1. Set a consistent work schedule and stick to it.
2. Use a timer or a calendar to keep track of your work hours.
3. Create a dedicated workspace and minimize distractions.
4. Take regular breaks to rest and recharge.
5. Use a Pomodoro technique, working for 25 minutes and taking a 5-minute break.
```

#### o03 (open_ended, candidate)

Prompt: Write a two-line haiku about rain.

Reference output:
```
Raindrops on leaves,  
Nature's gentle symphony,  
Peace in the storm.
```
Candidate output:
```
Rain falls softly,
Nature's gentle symphony.
```

#### o05 (open_ended, candidate)

Prompt: Suggest a name for a coffee shop in Lviv.

Reference output:
```
"La Bocca di Luce" (The Light of Lviv)
```
Candidate output:
```
"Le Vieux Café"
```

#### o06 (open_ended, candidate)

Prompt: Write a one-sentence welcome message for a new team member.

Reference output:
```
Welcome to our team! We're excited to have you join us.
```
Candidate output:
```
Welcome to our team! We're excited to have you on board and look forward to working with you.
```

#### o07 (open_ended, candidate)

Prompt: Describe the taste of a lemon in one sentence.

Reference output:
```
A lemon has a sharp, citrusy taste.
```
Candidate output:
```
A lemon has a sweet, tangy taste.
```

#### o08 (open_ended, candidate)

Prompt: Give one reason to learn a second language.

Reference output:
```
One reason to learn a second language is to improve communication skills and expand one's cultural understanding.
```
Candidate output:
```
One reason to learn a second language is to communicate effectively with people from other cultures and to expand one's knowledge and understanding of the world.
```

#### o09 (open_ended, candidate)

Prompt: Write a one-line motto for a running club.

Reference output:
```
"Runners unite, together we win."
```
Candidate output:
```
"Runners unite, for together we can achieve more."
```

#### o10 (open_ended, candidate)

Prompt: Explain in one sentence how a bicycle works.

Reference output:
```
A bicycle uses a chain, pedals, and wheels to move forward and backward.
```
Candidate output:
```
A bicycle is a two-wheeled vehicle with two wheels attached to a frame, used for transportation and exercise.
```

#### o12 (open_ended, candidate)

Prompt: Write a one-sentence apology for being late to a meeting.

Reference output:
```
I am deeply sorry for being late to the meeting, as I was unable to attend due to unforeseen circumstances.
```
Candidate output:
```
I am deeply sorry for being late to the meeting, as I have been on a business trip.
```

#### o13 (open_ended, candidate)

Prompt: Describe a perfect morning in one sentence.

Reference output:
```
A perfect morning is one where you wake up feeling refreshed, energized, and ready to start your day with a sense of purpose and excitement.
```
Candidate output:
```
A perfect morning is one of calmness, fresh air, and a sense of peace and contentment.
```

#### o14 (open_ended, candidate)

Prompt: Give one tip for saving money on groceries.

Reference output:
```
Buy in bulk and use coupons.
```
Candidate output:
```
Buy in bulk, shop sales, compare prices, and use coupons.
```

#### o15 (open_ended, candidate)

Prompt: Write a one-line toast for a friend's birthday.

Reference output:
```
May your birthday be filled with joy, love, and happiness!
```
Candidate output:
```
Happy birthday, [Friend's Name], and wish you a very special and joyful birthday!
```

#### o16 (open_ended, candidate)

Prompt: Explain in one sentence why the Moon changes shape in the sky.

Reference output:
```
The Moon's phases are caused by its distance from Earth and its position in its orbit, resulting in varying sizes and shapes in the sky.
```
Candidate output:
```
The Moon's phases are caused by its distance from the Earth and the angle it makes with the Sun.
```

#### t03 (tool_call, candidate)

Prompt: Search the docs for how to reset a password.

Reference output:
```
{"tool": "search_docs", "arguments": {"query": "reset password"}}
```
Candidate output:
```
{"tool": "search_docs", "arguments": {"query": "how to reset password"}}
```

#### t04 (tool_call, candidate)

Prompt: Send an email to ana@example.com with subject 'Meeting tomorrow'.

Reference output:
```
{"tool": "send_email", "arguments": {"to": "ana@example.com", "subject": "Meeting tomorrow"}}
```
Candidate output:
```
{"tool": "send_email", "arguments": {"to": "ana@example.com", "subject": "Meeting tomorrow", "from_unit": "mm/dd/yyyy", "to_unit": "yyyy/mm/dd", "text": "Meeting tomorrow at 10:00 AM."}}
```

#### t05 (tool_call, candidate)

Prompt: Remind me to call Mom in 30 minutes.

Reference output:
```
{"tool": "send_email", "arguments": {"to": "mom@example.com", "subject": "Call Mom in 30 minutes", "text": "Mom, it's time to call."}}
```
Candidate output:
```
{"tool": "send_email", "arguments": {"to": "mom@example.com", "subject": "Call Mom in 30 minutes", "text": "Call Mom in 30 minutes."}}
```

#### t07 (tool_call, candidate)

Prompt: What is the weather in Tokyo?

Reference output:
```
{"tool": "get_weather", "arguments": {"city": "Tokyo"}}
```
Candidate output:
```
To answer your question, I will use the get_weather tool to find the current weather in Tokyo.
```

#### t10 (tool_call, candidate)

Prompt: Send an email to bob@example.com with subject 'Invoice'.

Reference output:
```
{"tool": "send_email", "arguments": {"to": "bob@example.com", "subject": "Invoice"}}
```
Candidate output:
```
{"tool": "send_email", "arguments": {"to": "bob@example.com", "subject": "Invoice", "from": "your_email@example.com", "from_unit": "your_email", "to_unit": "your_email"}}
```

#### t11 (tool_call, candidate)

Prompt: Remind me to water the plants in 60 minutes.

Reference output:
```
{"tool": "send_email", "arguments": {"to": "user@example.com", "subject": "Water the plants in 60 minutes", "text": "Hey user! It's time to water the plants. You have 60 minutes. Don't forget!"}}
```
Candidate output:
```
{"tool": "send_email", "arguments": {"to": "user@example.com", "subject": "Water plants in 60 minutes", "text": "Dear user, please water the plants in 60 minutes."}}
```

### Provenance

- Reference model: qwen2.5-0.5b-instruct-q8_0 (sha256 `ca59ca7f13d0e15a8cfa77bd17e65d24f6844b554a7b6c12e07a5f89ff76844e`)
- Candidate model: qwen2.5-0.5b-instruct-q4_k_m (sha256 `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`)
- Runner: llama-server (llama.cpp/build/bin/llama-server) (commit e95426f)
- Serving path: server
- Corpus: ServeDiff probe corpus v1 (sha256 `d839618c8c65b53ec739606071dadcba5c1a071349d5447ab84eda0d7f386f9d`)
- Generation: greedy, temperature 0, seed 0, 128 max tokens, stop <|im_end|>, context 1024, ChatML
- Gate thresholds: FAIL if exact divergence >= 2%, any structured-JSON validity loss, or any tool-call correct->wrong flip; INCONCLUSIVE if null divergence >= half the candidate divergence
- Run started: 2026-11-09T08:20:02Z, finished: 2026-11-09T08:28:28Z
- Raw output ref: sha256 `b6093c57c05eae5eb423df3cbbc9e0111a862057abf6a3b98719d07f958330f3`
- Raw output cand: sha256 `09c01c7226c9f124a67d0ca8b7bf81cf9694ae164c69aed7afafeade4a8e4ac4`
- Raw output null: sha256 `f0a443a684cd82bf4377f30cec4b6a5224e1fdba787f2219060b1716a8e7a6ef`
