<script setup lang="ts">
import { onMounted, ref } from "vue";
import { api } from "./types";

const data = ref<any>(null),
  error = ref(""),
  view = ref("source");
const views = [
  { id: "source", title: "Source & processing" },
  { id: "requests", title: "Requests & tools" },
  { id: "representation", title: "Training representation" },
];
const figures: Record<string, { name: string; caption: string }[]> = {
  source: [
    {
      name: "01_data_lineage",
      caption:
        "Published POIs, project estimates, synthetic requests and expert labels have different origins.",
    },
    {
      name: "02_cleaning_decisions",
      caption:
        "Every one of the 335 source records has a saved selection decision. Scope and quotas reduce the snapshot to 100 POIs.",
    },
    {
      name: "03_poi_profile",
      caption:
        "Category quotas shape coverage. Source zero prices remain unverified; coordinates have no verified CRS or update dates.",
    },
  ],
  requests: [
    {
      name: "04_task_distributions",
      caption:
        "Counts describe rule-generated requests, not real traveler demand. Required and excluded flags can overlap.",
    },
    {
      name: "06_tool_trajectories",
      caption:
        "8,690 actual expert tool exchanges. The 660 negative responses are intentional training examples, not model failure rates.",
    },
  ],
  representation: [
    {
      name: "05_token_supervision",
      caption:
        "All 2,200 train/validation examples exceed 2,048 text tokens; none truncate at 3,072. Text, supervised targets and padding are counted separately.",
    },
    {
      name: "07_native_representation",
      caption:
        "A saved training example, tokenized again using the unchanged official template. No model prediction is shown here.",
    },
  ],
};
onMounted(async () => {
  try {
    data.value = await api("/dataset/eda");
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  }
});
</script>

<template>
  <section
    class="data-explorer"
    aria-label="Data provenance and representation"
  >
    <article class="panel padded">
      <span class="eyebrow">DATA EDA / FROZEN FORMAL-V1</span>
      <h2>From source records to supervised examples.</h2>
      <p>
        Trace where the data came from, what was changed, and what the model
        actually learns from.
      </p>
      <div class="eda-tabs" role="tablist" aria-label="Data analysis views">
        <button
          v-for="item in views"
          :key="item.id"
          role="tab"
          :aria-selected="view === item.id"
          :class="{ active: view === item.id }"
          @click="view = item.id"
        >
          {{ item.title }}
        </button>
      </div>
      <p v-if="error" role="alert">{{ error }}</p>
      <p v-else-if="!data">Loading saved data evidence…</p>
      <template v-else>
        <div v-if="view === 'source'" class="eda-content">
          <div class="eda-origins">
            <div>
              <b>Published snapshot</b>
              <p>
                ChinaTravel-Sandbox 2026.08.2 · 335 Beijing source rows · CC BY
                4.0
              </p>
              <a
                :href="data.summary.origin.url"
                target="_blank"
                rel="noreferrer"
                >Pinned source and attribution ↗</a
              >
            </div>
            <div>
              <b>Project constructions</b>
              <p>
                Rule-based requests, offline expert trajectories and
                distance-based transport estimates.
              </p>
              <p>
                MiniMind supplies the official starting model and tokenizer.
                Agent-STAR is a method reference only.
              </p>
            </div>
          </div>
          <h3>A real source row → a typed POI</h3>
          <p>
            {{ data.summary.source_example.name }} · CSV row
            {{ data.summary.source_example.source_row }}. Every selected POI
            retains its source ID, revision and original record.
          </p>
          <div class="table-scroll">
            <table class="representation-table">
              <thead>
                <tr>
                  <th>Source field / value</th>
                  <th>Representation</th>
                  <th>Processing rule</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>id = {{ data.summary.source_example.raw.id }}</td>
                  <td>{{ data.summary.source_example.processed.id }}</td>
                  <td>City prefix + stable source ID</td>
                </tr>
                <tr>
                  <td>type = {{ data.summary.source_example.raw.type }}</td>
                  <td>{{ data.summary.source_example.processed.category }}</td>
                  <td>Fixed category mapping</td>
                </tr>
                <tr>
                  <td>
                    price = {{ data.summary.source_example.raw.price }} CNY
                  </td>
                  <td>
                    {{ data.summary.source_example.processed.price_cents }}
                    cents
                  </td>
                  <td>
                    Exact decimal × 100; never fill missing values with zero
                  </td>
                </tr>
                <tr>
                  <td>
                    {{ data.summary.source_example.raw.opentime }}–{{
                      data.summary.source_example.raw.endtime
                    }}
                  </td>
                  <td>
                    {{ data.summary.source_example.processed.open_minute }}–{{
                      data.summary.source_example.processed.close_minute
                    }}
                    minutes
                  </td>
                  <td>Minutes after midnight; day intervals only</td>
                </tr>
                <tr>
                  <td>
                    Minimum stay =
                    {{ data.summary.source_example.raw.recommendmintime }} hours
                  </td>
                  <td>
                    {{ data.summary.source_example.processed.stay_minutes }}
                    minutes
                  </td>
                  <td>Ceiling of source hours × 60</td>
                </tr>
                <tr>
                  <td>CRS / update date unspecified</td>
                  <td>Unverified / null</td>
                  <td>Preserve unknown metadata</td>
                </tr>
              </tbody>
            </table>
          </div>
          <p class="field-note">
            Source quality: 0 blank fields across 335 rows; 0 invalid rows and 0
            duplicate source IDs. Selected snapshot: 68 source-zero prices, 100
            unknown update dates and 100 unverified coordinate reference
            systems. The 9,900 transport legs estimate inter-POI travel only.
          </p>
        </div>
        <div v-if="view === 'requests'" class="eda-content">
          <h3>Constructed requests, grouped before training.</h3>
          <div class="table-scroll">
            <table class="split-table">
              <thead>
                <tr>
                  <th>Split</th>
                  <th>Requests</th>
                  <th>Groups</th>
                  <th>Regular / repair / infeasible</th>
                  <th>Expert SFT rows</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(row, split) in data.summary.splits" :key="split">
                  <th>{{ split }}</th>
                  <td>{{ row.tasks }}</td>
                  <td>{{ row.groups }}</td>
                  <td>
                    {{ row.kind_counts.regular }} /
                    {{ row.kind_counts.repair }} /
                    {{ row.kind_counts.infeasible }}
                  </td>
                  <td>{{ data.summary.native_sft_rows[split] }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <p>
            The generator samples budgets, time windows, stops, preferences,
            required and excluded POIs. Shared anchors, normalized constraints
            and expert target sets are grouped before language templates and
            repair exchanges are generated.
          </p>
          <p class="field-note">
            Cross-split group, request, wording, anchor, template and target-set
            overlap checks are zero. All splits share the same 100-POI database;
            this does not measure unseen-city generalization. Test has 200
            public requests and no expert SFT traces in model inputs.
          </p>
          <details>
            <summary>Show saved overlap checks</summary>
            <pre>{{
              JSON.stringify(data.summary.split_overlap_audit, null, 2)
            }}</pre>
          </details>
        </div>
        <div v-if="view === 'representation'" class="eda-content">
          <h3>
            CSV → SQLite → typed constraints → native JSONL → token IDs + labels
          </h3>
          <p>
            Money uses integer cents; time uses minutes or validated HH:MM;
            stable POI IDs link tool responses to the same read-only snapshot.
            Native JSONL keeps only conversations. Task IDs and split metadata
            live in separate files.
          </p>
          <p>
            <b>Actual expert training example</b> ·
            {{ data.representation.task_id }}
          </p>
          <blockquote>{{ data.representation.user_request }}</blockquote>
          <p>
            {{ data.representation.text_tokens }} text tokens +
            {{ data.representation.padding_tokens }} padding =
            {{ data.representation.max_length }} input positions;
            {{ data.representation.supervised_tokens }} assistant targets.
            System, user, tool responses, assistant headers and padding have
            label −100. Assistant bodies and EOS are supervised.
          </p>
          <details>
            <summary>
              Inspect the first native tool call and real saved response
            </summary>
            <pre>{{
              JSON.stringify(
                {
                  assistant: data.representation.first_call,
                  tool: data.representation.first_result,
                },
                null,
                2,
              )
            }}</pre>
          </details>
          <p class="field-note">
            Tools and tool_calls are JSON strings required by the original
            MiniMind loader. Tool responses render inside user wrappers while
            keeping their loss labels ignored. Causal prediction shifts labels
            by one token. The offline expert chooses training actions; runtime
            tools never substitute its solver for the model.
          </p>
        </div>
      </template>
    </article>
    <template v-if="data">
      <figure
        v-for="figure in figures[view]"
        :key="figure.name"
        class="panel figure-panel eda-figure"
      >
        <img
          :src="'/api/dataset/figures/' + figure.name"
          :alt="figure.caption"
        />
        <figcaption>
          {{ figure.caption }}
          <a
            :href="'/api/dataset/figures/' + figure.name"
            :download="figure.name + '.svg'"
            >Download SVG</a
          >
        </figcaption>
      </figure>
    </template>
  </section>
</template>

<style scoped>
.data-explorer {
  margin: 24px 0;
}
.eda-tabs {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin: 22px 0;
}
.eda-tabs button {
  border: 1px solid #d5dfd0;
  background: #f7f9f3;
  color: #52664b;
  padding: 10px 14px;
  border-radius: 5px;
  cursor: pointer;
  font: inherit;
  font-size: 12px;
}
.eda-tabs button.active {
  background: #526f49;
  color: white;
}
.eda-content {
  font-size: 13px;
  line-height: 1.8;
}
.eda-origins {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 25px;
  margin-bottom: 28px;
}
.eda-origins > div {
  border-left: 3px solid #c6d2c0;
  padding-left: 16px;
}
.eda-content h3 {
  line-height: 1.5;
  font-size: 16px;
}
.eda-content a,
figcaption a {
  color: #526f49;
}
.eda-content blockquote {
  margin: 16px 0;
  padding: 14px 18px;
  background: #f4f7f0;
  border-left: 3px solid #c6d2c0;
}
.eda-figure {
  margin: 18px 0;
}
.eda-figure img {
  display: block;
  width: 100%;
  height: auto;
}
figcaption {
  color: #62705d;
  font-size: 12px;
  line-height: 1.8;
  padding: 10px;
}
figcaption a {
  display: inline-block;
  margin-left: 10px;
}
@media (max-width: 640px) {
  .eda-origins {
    grid-template-columns: 1fr;
    gap: 15px;
  }
  .eda-tabs button {
    font-size: 11px;
    padding: 9px;
  }
}
</style>
