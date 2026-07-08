"""Locust load test for techmarket.lab, ported from the Selenium bot's three
personas (BrowsingScenario / SearchingScenario / FormFillingScenario).

Persona mix (60/30/10) mirrors MixedTrafficRunner.java's weighted sampling.
Page transitions use the same Markov matrices as BotPersonas.java, and
inter-navigation waits use the same CICIDS-derived TimingProfiles as the
Selenium bot (see locust_ids/timing_profile.py). Every navigation is logged
to nav_log.csv (locust_ids/request_logger.py) for http_level_comparison.py.
"""
import random
import uuid

import gevent
from locust import HttpUser, constant, task

from locust_ids import form_data, markov, request_logger, session_intensity, timing_profile
from locust_ids.bot_state import BotState as S

request_logger.register()

SUBMIT_SETTLE_S = 2.5
RETURN_TO_HOME_PROB = 0.30


class TechMarketUser(HttpUser):
    abstract = True
    host = "http://techmarket.lab"
    wait_time = constant(0)

    persona_name: str

    def on_start(self):
        self.session_id = uuid.uuid4().hex
        self._session_start_pending = True

    def nav(self, path: str, name: str = None, **kwargs):
        is_session_start = self._session_start_pending
        self._session_start_pending = False
        return self.client.get(path, name=name or path,
                                context={"persona": self.persona_name, "session_id": self.session_id,
                                         "is_session_start": is_session_start},
                                **kwargs)

    def wait_between_actions(self, timing: timing_profile.TimingProfile):
        if timing.should_have_active_idle_cycle():
            gevent.sleep(timing.sample_active_duration_ms() / 1000.0)
            gevent.sleep(timing.sample_idle_duration_ms() / 1000.0)
        else:
            gevent.sleep(timing.sample_fwd_wait_ms() / 1000.0)


class BrowsingUser(TechMarketUser):
    """Frequently visits product detail pages. See BotPersonas.browsingModel()."""
    weight = 60
    persona_name = "browsing"

    def on_start(self):
        super().on_start()
        self.model = markov.browsing_model()
        self.timing = timing_profile.browsing()

    @task
    def session(self):
        self._session_start_pending = True
        self.nav("/index.html")
        self.wait_between_actions(self.timing)
        current = S.HOME
        action_count = session_intensity.BROWSING.sample()

        for _ in range(action_count):
            nxt = self.model.next_state(current)

            if nxt == S.PRODUCT_DETAIL:
                if current != S.PRODUCTS:
                    self.nav("/products.html")
                    self.wait_between_actions(self.timing)
                pid = random.randint(1, 8)
                self.nav(f"/products/product-{pid}.html", name="/products/product-[n].html")
            elif nxt == S.HOME:
                self.nav("/index.html")
            elif nxt == S.PRODUCTS:
                self.nav("/products.html")
            elif nxt == S.ABOUT:
                self.nav("/about.html")
            elif nxt == S.CONTACT:
                self.nav("/contact.html")

            current = nxt
            self.wait_between_actions(self.timing)


class SearchingUser(TechMarketUser):
    """Heavy PRODUCTS->PRODUCT_DETAIL flow; visits CONTACT but never fills it.
    See BotPersonas.searchingModel(). 'Add to cart' never issues a request in
    the real bot either (it's a client-side JS alert), so it's a no-op here."""
    weight = 30
    persona_name = "searching"

    def on_start(self):
        super().on_start()
        self.model = markov.searching_model()
        self.timing = timing_profile.searching()

    @task
    def session(self):
        self._session_start_pending = True
        self.nav("/index.html")
        self.wait_between_actions(self.timing)
        current = S.HOME
        action_count = session_intensity.SEARCHING.sample()

        for _ in range(action_count):
            nxt = self.model.next_state(current)

            if nxt == S.PRODUCT_DETAIL:
                if current != S.PRODUCTS:
                    self.nav("/products.html")
                    self.wait_between_actions(self.timing)
                pid = random.randint(1, 8)
                self.nav(f"/products/product-{pid}.html", name="/products/product-[n].html")
            elif nxt == S.HOME:
                self.nav("/index.html")
            elif nxt == S.PRODUCTS:
                self.nav("/products.html")
            elif nxt == S.ABOUT:
                self.nav("/about.html")
            elif nxt == S.CONTACT:
                self.nav("/contact.html")

            current = nxt
            self.wait_between_actions(self.timing)


class FormFillingUser(TechMarketUser):
    """Phase-based: brief orientation (entry Markov model) then a contact-form
    submission. See FormFillingScenario.java."""
    weight = 10
    persona_name = "formfilling"

    def on_start(self):
        super().on_start()
        self.entry_model = markov.form_filling_model()
        self.timing = timing_profile.form_filling()

    @task
    def session(self):
        self._session_start_pending = True
        self._run_entry_phase()
        self._run_contact_phase()

        if random.random() < RETURN_TO_HOME_PROB:
            self.nav("/index.html")
            gevent.sleep(SUBMIT_SETTLE_S)

    def _run_entry_phase(self):
        entry_count = session_intensity.FORM_FILLING.sample()
        current = S.HOME

        for _ in range(entry_count):
            nxt = self.entry_model.next_state(current)
            if nxt == S.PRODUCTS:
                self.nav("/products.html")
            elif nxt == S.ABOUT:
                self.nav("/about.html")
            else:
                self.nav("/index.html")
            current = nxt
            self.wait_between_actions(self.timing)

    def _run_contact_phase(self):
        self.nav("/contact.html")

        for _ in range(5):
            gevent.sleep(random.uniform(0.4, 1.2))

        with self.client.post(
            "/submit-contact",
            data={
                "name": form_data.random_name(),
                "email": form_data.random_email(),
                "subject": form_data.random_subject(),
                "message": form_data.random_message(),
            },
            name="/submit-contact",
            context={"persona": self.persona_name, "session_id": self.session_id},
            catch_response=True,
        ) as resp:
            # Nginx has no handler for this route (404 is expected — the real
            # bot doesn't check the response either); don't count it as a failure.
            resp.success()

        gevent.sleep(SUBMIT_SETTLE_S)
