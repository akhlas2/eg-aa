// GraphQL queries against the OctoMesh tenant, ported from the prototype
// (eg-aa/backend/octomesh_client.py and main.py). Endpoint:
//   POST {OCTO_ASSETS_URL}/tenants/{OCTO_TENANT}/GraphQL   (Bearer token, client credentials)
//
// Known OctoMesh behaviour (see "OctoMesh-Datenprobleme – Mandant eg-ttm"):
// paging a `simple` query WITHOUT a sort order returns rows in random order, so pages
// overlap (duplicates) and miss rows. DAY_ROWS_QUERY therefore always sorts.

/** Archive with the 15-minute values. */
export const ARCHIVE_15MIN = 'ec0000000000000000000a01';

/** All measurement anchors (one per register) with their metering point. */
export const METER_SERIES_QUERY = /* GraphQL */ `
  query MeterSeries {
    runtime {
      basicEnergyEnergyMeasurement(first: 100) {
        totalCount
        pageInfo {
          hasNextPage
          endCursor
        }
        items {
          rtId
          obisCode
          parent(ckTypeIds: ["EnergyCommunity/Consumer", "EnergyCommunity/Producer"]) {
            items {
              __typename
              ... on EnergyCommunityConsumer {
                rtId
                meteringPointNumber
                name
              }
              ... on EnergyCommunityProducer {
                rtId
                meteringPointNumber
                name
              }
            }
          }
        }
      }
    }
  }
`;

/**
 * 15-minute rows of several anchors for a UTC time range, verified against the live schema:
 * - `timestamp` is the interval END, column `window_start` the interval START.
 * - `from`/`to` select a Vienna day exactly when set to its UTC bounds.
 * - Sorted by window_start and rtId, so paging with `after` neither repeats nor skips rows.
 */
export const DAY_ROWS_QUERY = /* GraphQL */ `
  query DayRows(
    $archive: OctoObjectId!
    $anchors: [OctoObjectId]
    $from: DateTime
    $to: DateTime
    $first: Int
    $after: String
  ) {
    streamData {
      transientStreamDataQuery {
        simple(
          archiveRtId: $archive
          rtIds: $anchors
          columnPaths: ["Amount.Value", "Amount.Unit", "DataQuality", "window_start"]
          arg: { from: $from, to: $to, queryMode: DEFAULT }
          sortOrder: [
            { attributePath: "window_start", sortOrder: ASCENDING }
            { attributePath: "rtId", sortOrder: ASCENDING }
          ]
          first: 1
        ) {
          items {
            rows(first: $first, after: $after) {
              totalCount
              pageInfo {
                hasNextPage
                endCursor
              }
              items {
                rtId
                timestamp
                cells {
                  items {
                    attributePath
                    value
                  }
                }
              }
            }
          }
        }
      }
    }
  }
`;

/** Daily sum and count per register for the whole community (used by the reference service). */
export const DAILY_SUMS_QUERY = /* GraphQL */ `
  query DailySums($archive: OctoObjectId!, $from: DateTime, $to: DateTime) {
    streamData {
      transientStreamDataQuery {
        groupingAggregation(
          archiveRtId: $archive
          groupByColumnPaths: ["ObisCode"]
          columnPaths: [
            { attributePath: "Amount.Value", aggregationType: SUM }
            { attributePath: "Amount.Value", aggregationType: COUNT }
          ]
          arg: { from: $from, to: $to, queryMode: DEFAULT }
          first: 1
        ) {
          items {
            rows(first: 100) {
              items {
                cells(first: 10) {
                  items {
                    attributePath
                    value
                  }
                }
              }
            }
          }
        }
      }
    }
  }
`;
