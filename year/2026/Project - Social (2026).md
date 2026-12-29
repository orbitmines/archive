

---

# XOR Universe
Ok the last week I've been thinking about physics a lot, and would like to hear what someone thinks who knows more of physics than I do about one of the specific ideas I had.

So yeah I was trying to come with ideas on how to recover electromagnetism & gravity-like things from local rules only. So the idea is currently that it's caused by some preference the universe has for locally satisfying XOR spatial relationships.

I came to the idea by thinking about what fundamentally is necessary for things like electrons/positrons, negative/positive charges existing. And them repelling/attracting and then in this example annihilating each-other. (Difference annihilates, sameness repells --> XOR)

So to expand on the idea...

Let's take a simple 1D example, have yet to figure it out properly with movement in fractal and integer dimensions, but the basis of the idea is there.

You annihilate when interacting with an opposite polarity (thus attracting):
![[Pasted image 20260805184141.png]]

Or turn around when interacting with the same polarity (thus repelling):
![[Pasted image 20260805184218.png]]

Then in this setup, if we say had perfectly charged fields (charge meaning a dominance of some polarity in some region), and aimed them at each-other. They would annihilate if they were opposite, move away if they were the same.

![[Screencast from 2026-08-04 17-39-29.webm]]

Then the interesting thing happens when you do the following: Gravitational waves are achieved by spinning a magnet real fast getting alternating waves of "positive/negative charges" -> which on net then are uncharged. Causing space to be annihilated when reaching other waves from other sources - All from local interactions.
![[Screencast from 2026-08-05 16-29-52.webm]]

So yeah was wondering if this was an interesting property for a way of unifying some ideas in physics. Or at least to get a physicists opinion on it. Ofc this would be more complicated in a 3d setting, but the base idea would be the same.

---

###### 2026-03-12
I've created a new repository which will contain all research ideas which are still in a developing stage: https://github.com/orbitmines/lab

Specifically for now, as I said in 2023, I was hoping to by 2026 have a sample gamified problem. So I'm probably going to for the next few months, place a focus on that. The obvious candidate is an optimization problem: The problem is well-defined (not an open problem like much of coding), there's a definite equivalence to what kind of program we're looking for. Now the tricky part is figuring out how to map searching the space of possible programs to the lower-dimensional space that is a game UI. So that's going to be the main challenge, let's see if I can think of some good ideas.

Essentially what I'm looking for is a way to guide the computers exploration of possible programs in such a way that there's two-way feedback between the UI and the currently explored algorithms by the computer; How do you effect world generation based on that feedback loop basically - where navigating through that world; or using certain items, is equivalent to adjusting the search algorithm.

My thinking is that compression is the simplest optimization problem which makes sense here to tackle: There's a definite benchmark for progress we can use in feedback, other things like optimizing a particular algorithm (like sorting) would require benchmarking execution speed only, this way we have an additional dimension for feedback: compression size. There's no ambiguity in the optimization result as we would have if you'd pick a problem like training an AI. Reversibility also makes for a nice property: searching is constrained.

We'll see, for now, I'll document progress in that repo! (Since OrbitMines infrastructure is still a WIP, I'll probably use something like Godot for the prototyping)
