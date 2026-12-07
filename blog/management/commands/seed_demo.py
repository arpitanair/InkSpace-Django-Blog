"""Create a repeatable editorial sample without usable demo credentials."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from blog.models import Category, Comment, Post


AUTHORS = [
    ("maya.chen", "Maya", "Chen"),
    ("daniel.brooks", "Daniel", "Brooks"),
    ("amara.okafor", "Amara", "Okafor"),
    ("leo.park", "Leo", "Park"),
]

# title, category, author index, cover style, excerpt, original article paragraphs
ARTICLES = [
    (
        "The quiet art of paying attention", "Life & Work", 0, "indigo",
        "In a world that asks us to move faster, noticing more might be the most radical thing we can do.",
        [
            "On my walk to the studio, there is a house with a blue door. I walked past it for three years before noticing the tiny brass bell beside the handle. Nothing about the street had changed. For once, I had left my headphones at home.",
            "Attention rarely announces itself as a grand practice. It begins with a small decision: to finish listening before preparing an answer, to leave a little space between one task and the next, to notice what a familiar place looks like in a different light. These moments are easy to overlook because they do not produce something we can tick off a list.",
            "For a week, I tried a simple experiment. Each evening, I wrote down one thing I had noticed that day. A colleague's careful way of arranging books. The changing rhythm of rain on a metal roof. The fact that I always reached for my phone when a problem became difficult. The exercise was less about collecting beautiful observations than becoming honest about where my mind went.",
            "That last observation changed how I work. When a draft becomes uncomfortable, I now sit with it for another five minutes. Sometimes I discover the next sentence. Sometimes I discover that the idea needs a different question. Either is more useful than another tour of my inbox.",
            "There is no need to turn attention into another measure of personal performance. Some days are busy, messy, and full of other people's needs. The practice is simply to return when we can. A conversation, a cup of tea, a single paragraph: any of them can be a place to begin.",
            "The blue door is still there. So is the bell. I notice both now, and occasionally I wonder what else has been waiting patiently for me to look up.",
        ],
    ),
    (
        "Good design leaves room to breathe", "Design", 2, "sage",
        "Why the spaces between things matter just as much as the things themselves.",
        [
            "The first version of our reading screen contained everything we thought a reader might need. There were related stories, author recommendations, sharing controls, reading progress, and a small invitation to subscribe. In a review, someone asked a question we should have asked earlier: where does the story begin?",
            "We removed half of the interface. Then we removed half of what remained. The result was not empty. It was easier to understand. A heading could be a heading because it no longer competed with four other elements for the same patch of attention.",
            "Whitespace is often discussed as a visual luxury, something reserved for fashion magazines or expensive products. In practice it is a way of organizing information. A little more distance between sections can explain a relationship more clearly than another border. A comfortable line length can make a difficult paragraph feel approachable.",
            "This applies beyond screens. A meeting agenda needs room for a question. A project plan needs time for a discovery. A good conversation needs a pause. Leaving space is a form of confidence: a belief that the important thing can stand on its own.",
            "Try removing one element from the next thing you make. Observe what becomes clearer. The goal is not to make everything minimal. It is to give each necessary thing the room it needs to be understood.",
        ],
    ),
    (
        "Build less. Make it matter more.", "Engineering", 1, "sand",
        "A case for smaller software, thoughtful constraints, and solving the problem in front of you.",
        [
            "Our most useful release last year consisted of a button, a clear error message, and a better default. It took three days to build. The six-month platform project we had originally proposed would have addressed a much larger set of hypothetical problems. The smaller release addressed the one people actually had.",
            "Engineering teams are good at imagining scale. We can sketch a future in which every component must support millions of events and every decision must be reversible without downtime. That skill matters. It can also distract us from understanding what today's user is trying to accomplish.",
            "Before adding a component, we now write down the specific failure it prevents. Before adding a setting, we ask who will choose it and what information they will use. These questions do not eliminate complexity. They help us spend complexity where it earns its place.",
            "A simple architecture still needs ownership, validation, tests, and clear failure behavior. Simplicity is not an excuse to skip the work that makes software dependable. It is a reason to concentrate that work on fewer moving parts.",
            "The best constraint we adopted was to deliver one complete path before expanding the system. Someone should be able to arrive with a real problem, finish the task, and understand the result. A small complete experience teaches us more than a large collection of disconnected capabilities.",
        ],
    ),
    (
        "Find your voice, one imperfect page at a time", "Writing", 0, "rose",
        "The writing practice that begins when you stop trying to sound like someone else.",
        [
            "For a long time, I thought voice was something a writer found and then kept. I read essays whose sentences seemed inevitable and assumed their authors had discovered a secret I was missing. My own drafts sounded like a room full of people talking over each other.",
            "The useful change came when I started writing letters I never sent. A letter has a reader. It has a reason to exist. You do not need to establish your authority in the opening paragraph; you need to tell someone something that matters to them.",
            "I began using that same approach for essays. Before drafting, I wrote the name of one person at the top of the page. What did they already know? What had they asked me? Which part of the subject would make them lean forward? The sentences became simpler because the task became clearer.",
            "Revision still matters. I cut the passages that were trying to impress, check the details, and look for the sentence where the piece becomes honest. But I no longer expect the first draft to sound finished. Its job is to make the next draft possible.",
            "Write a page today that only you need to understand. Tomorrow, decide what another reader might need. Your voice will be somewhere in the distance between those two acts.",
        ],
    ),
    (
        "What a neighborhood bookshop knows", "Culture", 3, "indigo",
        "On small places, unexpected conversations, and the communities we choose to keep.",
        [
            "The bookshop on our corner does not arrange every shelf by genre. One table is called books for a long train ride. Another is for people who think they do not like poetry. The recommendations feel like the beginning of a conversation instead of the result of a calculation.",
            "A good neighborhood place remembers more than your order. It notices how people use a space and makes room for them. At this shop, the low bench by the window became a children's reading corner because children kept sitting there. The monthly discussion group began because two customers disagreed about an ending.",
            "These are modest adjustments, but they contain an idea about community. A community is not a finished product that someone launches. It is a pattern of attention, repeated over time, that allows people to feel they belong.",
            "Digital spaces can learn from this. Clear rules matter, but so do the small invitations: a thoughtful question, a visible response, a way for a newcomer to contribute without first mastering an elaborate system.",
            "I went in last Saturday to buy a birthday present and left with a book for myself, a recommendation for a bakery, and the name of a local walking group. The transaction was over in a minute. The reason to return will last much longer.",
        ],
    ),
    (
        "A slower internet is still possible", "Culture", 2, "sand",
        "Personal websites, thoughtful newsletters, and the joy of finding something by wandering.",
        [
            "I found my favorite essay of the month through a link on a personal website that had not changed its layout in ten years. There was no feed, no trending section, and no suggestion that I should hurry. A person had read something they loved and wanted someone else to find it.",
            "We often talk about the internet as though its shape were inevitable. Yet each small website, reading list, forum, and carefully maintained archive offers a different way of spending time online. These places are still here. They are simply quieter than the systems built to keep calling us back.",
            "A slower internet does not require us to reject useful technology. It asks us to be deliberate about the rhythm of our attention. We can read a newsletter when we have time for it. We can follow a writer directly. We can save an article and return when the question it raises becomes relevant.",
            "Making one of these places is also a choice. Publish the useful note. Keep a page of references. Link generously to the people whose work helped you understand something. Small acts of curation give the web a human scale.",
            "This week I added a reading shelf to my own site. It has six links and a sentence about each. I do not know who will discover it. That uncertainty is part of what makes it feel like an invitation.",
        ],
    ),
    (
        "The questions behind a better product", "Design", 2, "rose",
        "Before opening your design tool, open a conversation about the problem.",
        [
            "A request for a new dashboard arrived with an unusually detailed wireframe. It showed metrics, filters, a chart, and an export control. Before building it, we asked the person who requested it to describe the last time they needed the information.",
            "They told us about a Friday afternoon spent checking whether three shipments had arrived. Most of the proposed dashboard would not have helped. A reliable status message, delivered at the right time, would have solved the problem.",
            "Questions are tools for making a problem more precise. What happened last time? What did you try? What would you do differently if you knew the answer? Concrete stories are usually more useful than general preferences because they reveal the conditions in which a product must work.",
            "This does not mean every request should become a research project. A ten-minute conversation can uncover the assumption that would otherwise take a month to correct. The point is to create room for understanding before committing to a shape.",
            "We eventually built a much smaller dashboard. It had fewer metrics, clearer language, and one prominent status. More importantly, the team knew why each piece was there.",
        ],
    ),
    (
        "Make time for the work only you can do", "Life & Work", 1, "sage",
        "A practical approach to protecting a little room for deep, meaningful work.",
        [
            "My calendar once looked like a careful arrangement of everyone else's priorities. Every meeting had a purpose, every invitation seemed reasonable, and the work that required sustained thought happened after the day was supposed to be over.",
            "I started by reserving two mornings a week for one project. The first few sessions were uncomfortable. Without a meeting to structure the time, I had to decide what progress meant. I learned to write a small, concrete intention before closing my email: outline the proposal, reproduce the bug, revise the opening.",
            "The boundary became easier to maintain when I explained its purpose to my team. This was time for work they were waiting for, not a private preference detached from shared responsibilities. We adjusted our meeting rhythm together.",
            "Protected time still gets interrupted. The useful question is whether an interruption is exceptional or routine. If it is routine, the schedule needs to reflect reality. A dependable hour is worth more than an imaginary perfect day.",
            "Look at the next week and choose one modest block. Give it a task with a visible finish. When the block ends, leave a note about where to begin next time. Continuity is often more helpful than intensity.",
        ],
    ),
    (
        "Readable code is an act of generosity", "Engineering", 3, "indigo",
        "Write software for the person who will open the file six months from now.",
        [
            "The most helpful comment I have encountered in a codebase was only two lines long. It explained why a perfectly reasonable alternative had failed under a particular operating condition. Those lines saved an afternoon and prevented a bug from returning.",
            "Readable code is not code that avoids every advanced idea. It is code that makes the important ideas discoverable. A clear name tells a reader what a value represents. A short function makes a decision visible. A useful test shows which behavior must survive a change.",
            "We review changes by asking what a future maintainer will need to know. Can they trace the request? Can they distinguish a business rule from an incidental detail? Will an error point them toward a useful next step? These questions connect style decisions to real work.",
            "Sometimes the clearest implementation is a little longer. A direct conditional may explain a choice better than a compressed expression. Repetition can be acceptable when two similar paths are likely to change for different reasons. The right abstraction should reduce the burden of understanding.",
            "The person maintaining the file may be you, after enough time has passed to make it unfamiliar. Leave them a path through the code. That is part of finishing the feature.",
        ],
    ),
    (
        "Keep a notebook for unfinished thoughts", "Writing", 0, "sand",
        "Some ideas need a place to wait before they are ready to become anything.",
        [
            "My notebook contains very few complete ideas. It has questions overheard on trains, awkward first sentences, descriptions of rooms, and a list of things I do not understand. For years I considered this evidence that I was using it badly.",
            "Then I noticed that the pieces I finished often began with something written months earlier. A stray observation became an opening. An unresolved question became the reason to interview someone. The notebook was useful precisely because it did not demand an immediate result.",
            "There is a kind of thinking that only happens when fragments are allowed to sit beside one another. A digital note can do this as well as paper. The important qualities are low friction, a reliable place to return, and permission to write something incomplete.",
            "I revisit a few pages each Friday. I do not organize everything. I mark anything that still feels alive and move a useful fragment into the project where it belongs. Most entries remain where they are, which is fine.",
            "Not every observation needs to become content. Some thoughts make a day richer simply by being noticed and written down. A notebook can be a record of that kind of attention too.",
        ],
    ),
    (
        "A small ritual for starting again", "Life & Work", 2, "rose",
        "How a ten-minute reset can make the next step feel possible.",
        [
            "Returning to a project after a break can feel harder than beginning it. The files are familiar, but the chain of decisions that connected them is gone. I used to spend the first hour rereading everything and the next hour avoiding the part I could not remember.",
            "Now I begin with ten minutes of orientation. I clear the desk, open the last useful note, and write three sentences: what this project is for, what is already true, and what the next action could be. The sentences do not need to be elegant. They need to be specific.",
            "That small ritual turns an indistinct obligation into a task. Instead of finishing the essay, I can check one source. Instead of improving the application, I can reproduce one reported error. The next step creates information that makes the step after it easier to see.",
            "At the end of a session, I leave a similar note for my future self. It is a quiet way of making the work welcoming. There will always be interruptions, travel, illness, and ordinary days when attention is scarce.",
            "A sustainable practice needs a way back in. Build that entrance while the project is still fresh in your mind.",
        ],
    ),
    (
        "The value of learning in public", "Engineering", 1, "sage",
        "Share the useful thing you just discovered, while you still remember what was confusing.",
        [
            "When I first wrote about a problem I had solved at work, I worried that the answer was too obvious. A colleague had already explained it to me in fifteen minutes. Surely everyone else knew it too. The post became the most useful thing on my small website.",
            "Beginners remember details that experts have compressed into intuition. The missing installation step, the misleading error, the distinction between two similar terms: these are precisely the things someone else may be searching for.",
            "Learning in public works best when the boundaries are clear. State what you tried, the environment you used, and the result you observed. Separate an explanation you have verified from a question you are still investigating. Link to the material that helped you.",
            "A useful note does not need to be a definitive guide. It can describe one reproducible example and its limits. Honest scope makes a piece more trustworthy and easier for someone else to build on.",
            "The next time something finally makes sense, write the explanation you needed an hour earlier. You may help a stranger. You will certainly leave a better record for yourself.",
        ],
    ),
]


class Command(BaseCommand):
    help = "Seed original demo articles, categories, authors, drafts and moderated comments; safe to rerun."

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        authors = []
        created_count = 0
        for username, first, last in AUTHORS:
            author, created = User.objects.get_or_create(
                username=username,
                defaults={"first_name": first, "last_name": last, "email": f"{username}@example.com"},
            )
            if created:
                author.set_unusable_password()
                author.save(update_fields=["password"])
            authors.append(author)

        descriptions = {
            "Design": "Thoughtful design, creative processes, and the details that make things work.",
            "Engineering": "Building dependable software, one clear idea at a time.",
            "Culture": "The places, people, and shared ideas that shape our everyday lives.",
            "Writing": "Finding your voice, keeping a practice, and putting ideas into words.",
            "Life & Work": "Making room for curiosity, attention, and a more intentional day.",
        }
        categories = {name: Category.objects.get_or_create(
            slug=slugify(name), defaults={"name": name, "description": description}
        )[0] for name, description in descriptions.items()}
        now = timezone.now()
        posts = []
        for index, (title, category, author_index, style, excerpt, paragraphs) in enumerate(ARTICLES):
            published_at = now - timedelta(days=index + 1)
            post, created = Post.objects.get_or_create(slug=slugify(title), defaults={
                "title": title, "author": authors[author_index],
                "category": categories[category], "excerpt": excerpt, "content": "\n\n".join(paragraphs),
                "status": Post.Status.PUBLISHED, "published_at": published_at, "cover_style": style,
            })
            if created:
                Post.objects.filter(pk=post.pk).update(created_at=published_at, updated_at=published_at)
                created_count += 1
            posts.append(post)

        for index, title in enumerate(("Notes on a more intentional creative life", "An honest guide to starting small", "A field guide to better questions")):
            _, created = Post.objects.get_or_create(slug=slugify(title), defaults={
                "title": title, "author": authors[index],
                "category": categories["Writing"], "status": Post.Status.DRAFT, "cover_style": "indigo",
                "excerpt": "A work in progress, kept private until the author chooses to publish.",
                "content": "Every project begins with a question. This private draft collects observations about how we make room for the work that matters.\n\nThe next step is to turn these notes into a story with a clear beginning, a useful example, and a question for the reader.",
            })
            created_count += int(created)

        remarks = [
            "The idea of leaving a little space between tasks really resonated with me. I tried the evening observation practice and noticed how often I rush past things.",
            "A thoughtful reminder that small, deliberate choices add up. Thank you for giving this idea such a clear shape.",
            "I am taking this question into our next team review. It is useful to have language for something we have been circling around.",
        ]
        for index, post in enumerate(posts[:6]):
            Comment.objects.get_or_create(post=post, author=authors[(index + 1) % len(authors)], body=remarks[index % 3], defaults={"approved": True})
        for index, post in enumerate(posts[:3]):
            Comment.objects.get_or_create(post=post, author=authors[(index + 2) % len(authors)], body="This gave me something useful to think about. I would love to hear more about your process.", defaults={"approved": False})

        self.stdout.write(self.style.SUCCESS(f"Demo ready: {len(categories)} categories, {len(authors)} authors; {created_count} new articles/drafts. Rerunning preserves existing edits."))
        self.stdout.write("Demo authors have no usable passwords. Register your own writer account; use createsuperuser for an administrator.")
