<script setup lang="ts">
import { computed } from "vue";
import RouteMap from "./RouteMap.vue";
import { money, type Trace, type Poi } from "./types";
const props = defineProps<{
  trace: Trace;
  pois: Poi[];
  title: string;
  source: string;
}>();
const plan = computed(() => props.trace.assessment.plan);
const name = (id: string) => props.pois.find((p) => p.id === id)?.name ?? id;
</script>
<template>
  <article class="result-card">
    <header class="result-head">
      <div>
        <span class="eyebrow">{{ source }}</span>
        <h3>{{ title }}</h3>
      </div>
      <span class="badge" :class="trace.assessment.valid ? 'good' : 'bad'">{{
        trace.assessment.valid
          ? plan
            ? "Valid itinerary"
            : "Verified infeasible"
          : "Incomplete / invalid"
      }}</span>
    </header>
    <div class="result-numbers">
      <span
        ><b>{{ trace.seconds.toFixed(2) }}s</b> task time</span
      ><span
        ><b>{{ trace.events.length }}</b> tool calls</span
      ><span
        ><b>{{ trace.generated_tokens }}</b> generated tokens</span
      >
    </div>
    <p v-if="trace.request" class="actual-request">
      <b>Request used</b> {{ trace.request }}
    </p>
    <div v-if="trace.repair?.applied" class="notice">
      System finalized an existing tool-supported result. Original model output
      remains in the trace.
    </div>
    <template v-if="plan"
      ><RouteMap :ids="plan.ids" :pois="pois" />
      <div class="cost-line">
        <span
          >Tickets <b>{{ money(plan.cost.tickets) }}</b></span
        ><span
          >Transport estimate <b>{{ money(plan.cost.transport) }}</b></span
        ><span
          >Total <b>{{ money(plan.cost.total) }}</b></span
        >
      </div>
      <ol class="itinerary">
        <li v-for="(visit, i) in plan.visits" :key="visit.id">
          <span class="stop-number">{{ Number(i) + 1 }}</span>
          <div>
            <strong>{{ name(visit.id) }}</strong><small
              >{{ visit.start }} – {{ visit.end }} ·
              {{ money(visit.ticket) }} ticket snapshot</small
            >
          </div>
        </li>
      </ol>
      <div class="checks">
        <span>✓ Budget</span><span>✓ Opening hours & time</span
        ><span>✓ Required / excluded stops</span>
      </div></template
    >
    <div v-else-if="trace.assessment.valid" class="empty-result">
      <span class="status-symbol">↔</span>
      <h3>This request is infeasible</h3>
      <p>{{ trace.final?.suggestion }}</p>
      <small
        >Verified against a global lower bound in the actual tool
        response.</small
      >
    </div>
    <div v-else class="failure-result">
      <h4>The model did not finish a valid plan</h4>
      <p>{{ trace.assessment.error }}</p>
      <small
        >Termination: {{ trace.termination }}. The original failure is
        retained.</small
      >
    </div>
    <details class="trace-details" open>
      <summary>
        Actual tool activity <span>{{ trace.events.length }} events</span>
      </summary>
      <div v-if="!trace.events.length" class="muted padded">
        No valid tool was executed. Check the raw model output below.
      </div>
      <details
        v-for="event in trace.events"
        :key="event.step"
        class="tool-event"
      >
        <summary>
          <span
            class="event-dot"
            :class="event.result.ok ? 'good' : 'bad'"
          ></span
          ><b>{{ event.step }}. {{ event.name }}</b
          ><span>{{ event.result.ok ? "OK" : event.result.error?.code }}</span>
        </summary>
        <pre>{{
          JSON.stringify(
            { arguments: event.arguments, result: event.result },
            null,
            2,
          )
        }}</pre>
      </details>
    </details>
    <details class="trace-details">
      <summary>Raw model output & final JSON</summary>
      <div v-for="(generation, i) in trace.generations" :key="i">
        <small class="eyebrow">Assistant turn {{ Number(i) + 1 }}</small>
        <pre>{{ generation.raw_output ?? generation.error }}</pre>
      </div>
      <pre>{{ JSON.stringify(trace.final, null, 2) }}</pre>
      <small v-if="trace.repair?.applied"
        >Original final:
        {{ JSON.stringify(trace.repair.original_final) }}</small
      >
    </details>
  </article>
</template>
