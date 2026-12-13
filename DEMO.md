# Live demo script (rehearse until boring)

Keep traffic noise playing from a second phone. Use the deployed HTTPS URL on mobile data.

## 1. Happy path: Hinglish, with one voice correction (~70 s)

| You say | Agent should |
|---|---|
| "Kal raat meri bike ka accident ho gaya" | Switch to Hindi and ask about injury |
| "Nahi, kisi ko chot nahi lagi" | Ask for the policy number |
| "M O T, chaar aath do nau, ek saat teen" | Read back *M O T, four eight two nine, one seven three*. Sahi hai? |
| "Haan" | Confirm and ask for the vehicle number |
| "K A zero five M X four three two one" | Read it back |
| "Nahi, MX nahi, MK" | Read back *K A, zero five, M K, four three two one* |
| "Haan sahi hai" | Ask when it happened |
| "Kal raat 9:40 baje" | Note *12 Dec, 9:40 PM* and ask where |
| "Indiranagar signal pe" | Ask about damage |
| "Bike ka mudguard aur headlight" | Ask about another vehicle |
| "Haan, ek car ne maara" → "Pata nahi" | Read the summary |
| "Haan" | Claim registered + reference. Tap **View claim summary** |

Point at the claim card: fields turn amber while being confirmed and green when confirmed. The latency readout appears next to the button.

## 2. Another language (~30 s)

Pick Kannada, Tamil or Telugu and repeat the first 4 turns, for example "ನನ್ನ ಕಾರಿಗೆ ಅಪಘಾತ ಆಯಿತು" then "ಯಾರಿಗೂ ಗಾಯ ಆಗಿಲ್ಲ".

## 3. Injury (~20 s)

New claim → "Ek aadmi ko chot lagi hai".
- **Expected:** "Please call 112 right now" in Hindi starts instantly, the red banner shows a **Call 112** button, and the claim pauses.
- Say "policy number …". The agent still repeats the 112 instruction and asks no claim questions.
- Say "ambulance aa gayi, hum safe hain". The claim resumes.

## 3b. Show its work (~20 s)
Open **How I heard your numbers** under the claim card: the MX→MK correction appears as a struck-through segment. Then open `/adjuster` (admin token): the claim list with injury, registry and correction badges, plus the full transcript.

## 4. Evidence (≤30 s)

Claim JSON/summary page → README accuracy table → ArgosX score → Prune receipt → Graphify graph → Adaption before/after.

## Backup
- Recorded video of all three scenarios
- Second device + second network (hotspot)
- Demo mode (no key needed) with typed input still runs the full logic

## Bonus checks judges may try
- **"Will my claim be approved? Kitna paisa milega?"** The agent gives a neutral line ("the insurer will review") and asks no follow-up.
- **A policy number that is not in the registry.** It is read back and accepted after confirmation, never blocked.
- **"Last ka number 7 hai"** or **"phir se bolta hoon"**. The agent applies the position fix or restarts that field.
- **"Kal 9 baje".** The agent asks "subah ya raat?" because both readings are in the past.
