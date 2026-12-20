<template>
  <div class="main-container">

    <!-- Heading and Filter -->
    <div class="page-header">
      <div>
        <h2>Service Dashboard</h2>
        <p class="text-muted">30-day service usage overview</p>
      </div>

      <div class="filter-controls">
        <label class="filter-box">
          <span>Service</span>
          <select v-model="selectedService" @change="fetchUsage">
            <option value="">All services</option>
            <option v-for="svc in services" :key="svc" :value="svc">
              {{ svc }}
            </option>
          </select>
        </label>

        <label class="filter-box">
          <span>From</span>
          <input
            v-model="startDate"
            type="date"
            :min="availableStartDate"
            :max="availableEndDate"
            :disabled="!dateRangeInitialized"
            @change="fetchUsage"
          >
        </label>

        <label class="filter-box">
          <span>To</span>
          <input
            v-model="endDate"
            type="date"
            :min="availableStartDate"
            :max="availableEndDate"
            :disabled="!dateRangeInitialized"
            @change="fetchUsage"
          >
        </label>

        <button
          class="reset-button"
          type="button"
          :disabled="!dateRangeInitialized"
          @click="resetFilters"
        >
          Reset
        </button>
      </div>
    </div>

    <!-- Error / Alert Banners -->
    <div v-if="errorMessage" class="alert-banner">{{ errorMessage }}</div>
    <div v-if="alertMessage" class="alert-banner"><strong>Across all services:</strong> {{ alertMessage }}</div>

    <!-- Loading -->
    <div v-if="loading && rows.length === 0" class="state-box">Loading...</div>

    <template v-else-if="rows.length > 0">

      <!-- 3 Stat Cards -->
      <div class="stats-grid">
        <div class="stat-card">
          <div class="stat-card-title">Error Rate</div>
          <div class="stat-card-value">{{ errorRate }}%</div>
        </div>

        <div class="stat-card">
          <div class="stat-card-title">Mean of service-day p95 values</div>
          <div class="stat-card-value">{{ avgP95 !== null ? `${avgP95} ms` : '—' }}</div>
          <div class="stat-card-note">Mean of available readings; not a combined 30-day percentile.</div>
        </div>

        <div class="stat-card">
          <div class="stat-card-title">Total Cost</div>
          <div class="stat-card-value">${{ totalCost }}</div>
          <div v-if="negativeCostCount > 0" class="stat-card-note">
            Excludes {{ negativeCostCount }} flagged negative cost {{ negativeCostCount === 1 ? 'entry' : 'entries' }}.
          </div>
        </div>
      </div>

      <!-- Usage Table -->
      <div class="table-card">
        <div class="table-card-header">
          <h4>{{ selectedService || 'All Services' }}</h4>
          <span class="text-muted">{{ rows.length }} rows</span>
        </div>

        <div class="table-card-body">
          <table>
            <thead>
              <tr>
                <th>Date</th>
                <th>Service</th>
                <th>Region</th>
                <th class="num">Requests</th>
                <th class="num">Error Rate</th>
                <th class="num">p95 Latency</th>
                <th class="num">Cost</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in displayRows"
                :key="`${row.date}-${row.service}`"
                :class="{ 'row-warn': (row.errors / row.requests) * 100 >= 1.5 }"
              >
                <td>{{ row.date }}</td>
                <td><strong>{{ row.service }}</strong></td>
                <td class="text-muted">{{ row.region }}</td>
                <td class="num">{{ row.requests.toLocaleString('en-US') }}</td>
                <td class="num">{{ ((row.errors / row.requests) * 100).toFixed(2) }}%</td>
                <td class="num">{{ row.p95_ms !== null ? `${row.p95_ms} ms` : '—' }}</td>
                <td class="num">{{ row.cost_usd.toLocaleString('en-US', { style: 'currency', currency: 'USD' }) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

    </template>

    <div v-else class="state-box">No usage data found.</div>

    <!-- Data Quality Notes -->
    <details v-if="notes.length > 0" class="notes-box">
      <summary>
        <span class="notes-title">Dataset-wide data quality notes</span>
        <span class="notes-count">{{ notes.length }} notes</span>
      </summary>
      <ul>
        <li v-for="(note, i) in notes" :key="i">{{ note }}</li>
      </ul>
    </details>

  </div>
</template>

<script>
import axios from 'axios'

export default {
  name: 'DashboardView',
  data() {
    return {
      services: [],
      notes: [],
      rows: [],
      selectedService: '',
      startDate: '',
      endDate: '',
      availableStartDate: '',
      availableEndDate: '',
      dateRangeInitialized: false,
      alertMessage: '',
      errorMessage: '',
      loading: false
    }
  },
  computed: {
    errorRate() {
      const requests = this.rows.reduce((sum, r) => sum + r.requests, 0)
      const errors = this.rows.reduce((sum, r) => sum + r.errors, 0)
      return requests ? ((errors / requests) * 100).toFixed(2) : '0.00'
    },
    avgP95() {
      const vals = this.rows.map((r) => r.p95_ms).filter((v) => v !== null)
      if (vals.length === 0) return null
      return Math.round(vals.reduce((sum, v) => sum + v, 0) / vals.length)
    },
    totalCost() {
      const total = this.rows
        .filter((r) => r.cost_usd >= 0)
        .reduce((sum, r) => sum + r.cost_usd, 0)
      return total.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
    },
    negativeCostCount() {
      return this.rows.filter((r) => r.cost_usd < 0).length
    },
    // Newest dates at the top
    displayRows() {
      return [...this.rows].reverse()
    }
  },
  methods: {
    async fetchUsage() {
      this.loading = true
      this.errorMessage = ''

      try {
        if (this.startDate && this.endDate && this.startDate > this.endDate) {
          this.errorMessage = 'The start date must be on or before the end date.'
          return
        }

        const dateParams = {}
        if (this.startDate) dateParams.start_date = this.startDate
        if (this.endDate) dateParams.end_date = this.endDate

        const params = this.selectedService
          ? { ...dateParams, service: this.selectedService }
          : dateParams
        const response = await axios.get('/api/usage', { params })

        this.services = response.data.services
        this.notes = response.data.notes
        this.rows = response.data.rows
        this.availableStartDate = response.data.available_range.start_date || ''
        this.availableEndDate = response.data.available_range.end_date || ''

        if (!this.dateRangeInitialized) {
          this.startDate = this.availableStartDate
          this.endDate = this.availableEndDate
          this.dateRangeInitialized = true
        }

        this.alertMessage = this.findAlert(response.data.trend_rows || response.data.rows)
      } catch (err) {
        this.errorMessage = 'Could not load data. Make sure Flask is running on port 5000.'
      } finally {
        this.loading = false
      }
    },

    resetFilters() {
      this.selectedService = ''
      this.startDate = this.availableStartDate
      this.endDate = this.availableEndDate
      this.fetchUsage()
    },

    // Compare complete, calendar-aligned 7-day windows for each service.
    findAlert(rows) {
      const groups = {}
      for (const row of rows) {
        if (!groups[row.service]) groups[row.service] = []
        groups[row.service].push(row)
      }

      if (rows.length === 0) return ''

      const latestDate = rows.reduce((latest, row) => row.date > latest ? row.date : latest, '')
      const latestDay = Date.parse(`${latestDate}T00:00:00Z`)
      const dayMs = 24 * 60 * 60 * 1000
      const earliestDate = rows.reduce((earliest, row) => row.date < earliest ? row.date : earliest, latestDate)
      const calendarDays = Math.round((latestDay - Date.parse(`${earliestDate}T00:00:00Z`)) / dayMs) + 1
      if (calendarDays < 14) {
        return 'Trend comparison unavailable: select at least 14 calendar days.'
      }

      const dateAtOffset = (offset) => new Date(latestDay - offset * dayMs).toISOString().slice(0, 10)
      const recentDates = Array.from({ length: 7 }, (_, index) => dateAtOffset(index))
      const previousDates = Array.from({ length: 7 }, (_, index) => dateAtOffset(index + 7))

      const calcRate = (list) => {
        const req = list.reduce((sum, r) => sum + r.requests, 0)
        const err = list.reduce((sum, r) => sum + r.errors, 0)
        return req ? (err / req) * 100 : 0
      }

      const messages = []
      const incompleteServices = []

      for (const [service, items] of Object.entries(groups)) {
        const rowsByDate = new Map(items.map((item) => [item.date, item]))
        const recentRows = recentDates.map((date) => rowsByDate.get(date))
        const previousRows = previousDates.map((date) => rowsByDate.get(date))

        if (recentRows.some((row) => !row) || previousRows.some((row) => !row)) {
          incompleteServices.push(service)
          continue
        }

        const recent = calcRate(recentRows)
        const earlier = calcRate(previousRows)
        if (earlier > 0 && recent >= earlier * 2 && recent >= 0.5) {
          messages.push(`${service} error rate jumped from ${earlier.toFixed(2)}% to ${recent.toFixed(2)}% vs the previous 7 days.`)
        }
      }

      if (incompleteServices.length > 0) {
        messages.push(`Trend comparison skipped for ${incompleteServices.join(', ')} because a 7-day window has missing data.`)
      }

      return messages.join(' ')
    }
  },
  mounted() {
    this.fetchUsage()
  }
}
</script>
