// Lightweight in-memory SWR cache shared across views and settings tabs.
// Lets remounted views paint the last known snapshot on frame 0 with zero loading flash
// while silently revalidating in the background, deduplicating concurrent in-flight fetches,
// and keeping dynamic key buckets bounded via LRU eviction.

                                                     

const store = new Map                 ();
const inFlight = new Map                          ();
const latestFetchSeq = new Map                ();
const listeners = new Map                            ();

                                     
                        
                            
 

                                                                
                  
 

function touchKey(key        , value         )       {
  store.delete(key);
  store.set(key, value);
}

function evictBucket(prefix        , maxEntries        )       {
  if (!prefix || maxEntries <= 0) return;
  let count = 0;
  for (const k of store.keys()) {
    if (k.startsWith(prefix)) count += 1;
  }
  if (count <= maxEntries) return;
  let toRemove = count - maxEntries;
  for (const k of store.keys()) {
    if (!k.startsWith(prefix)) continue;
    store.delete(k);
    toRemove -= 1;
    if (toRemove <= 0) break;
  }
}

export function getCached   (key        )                {
  if (!store.has(key)) return undefined;
  const val = store.get(key)     ;
  // Refresh LRU recency on read.
  touchKey(key, val);
  return val;
}

export function hasCached(key        )          {
  return store.has(key);
}

export function setCached   (key        , value   , opts                     )       {
  touchKey(key, value);
  if (opts?.bucketPrefix && opts.maxBucketEntries) {
    evictBucket(opts.bucketPrefix, opts.maxBucketEntries);
  }
  const set = listeners.get(key);
  if (set) {
    for (const fn of set) {
      fn(value);
    }
  }
}

export function deleteCached(key        )       {
  store.delete(key);
  inFlight.delete(key);
  latestFetchSeq.set(key, (latestFetchSeq.get(key) ?? 0) + 1);
}

export function deleteCachedByPrefix(prefix        )       {
  if (!prefix) return;
  for (const k of Array.from(store.keys())) {
    if (k.startsWith(prefix)) {
      store.delete(k);
    }
  }
  for (const k of Array.from(inFlight.keys())) {
    if (k.startsWith(prefix)) {
      inFlight.delete(k);
      latestFetchSeq.set(k, (latestFetchSeq.get(k) ?? 0) + 1);
    }
  }
}

export function subscribeCached   (key        , listener                  )             {
  let set = listeners.get(key);
  if (!set) {
    set = new Set();
    listeners.set(key, set);
  }
  const wrapped = listener                 ;
  set.add(wrapped);
  return () => {
    const curr = listeners.get(key);
    if (!curr) return;
    curr.delete(wrapped);
    if (curr.size === 0) {
      listeners.delete(key);
    }
  };
}

export function fetchCached   (
  key        ,
  fetcher                  ,
  opts                     ,
)             {
  if (!opts?.force) {
    const pending = inFlight.get(key);
    if (pending) {
      return pending              ;
    }
  }
  const seq = (latestFetchSeq.get(key) ?? 0) + 1;
  latestFetchSeq.set(key, seq);
  let raw            ;
  try {
    raw = Promise.resolve(fetcher());
  } catch (err) {
    return Promise.reject(err);
  }
  const run = raw.then((value) => {
    if (latestFetchSeq.get(key) === seq) {
      setCached(key, value, opts);
    }
    return value;
  });
  inFlight.set(key, run);
  return run.finally(() => {
    if (inFlight.get(key) === run) {
      inFlight.delete(key);
    }
  });
}

export function clearViewCache()       {
  store.clear();
  inFlight.clear();
  latestFetchSeq.clear();
  listeners.clear();
}

export const VIEW_CACHE_KEYS = {
  accounts: "accounts:snapshot",
  harnesses: "harnesses:list",
  library: "library:view",
  browserStatus: "library:browser-status",
  webSearchStatus: "library:web-search-status",
  ingressSources: "ingress:sources",
  topicAutoPin: "settings:topic-auto-pin",
  autoArchive: "settings:auto-archive",
  commonsOverview: "commons:overview",
  commonsRowsPrefix: "commons:rows:",
  usageQuotas: "usage:quotas",
  usageSettings: "usage:settings",
  usageSummaryPrefix: "usage:summary:",
  usageLedgerPrefix: "usage:ledger:",
  usageHeatmapPrefix: "usage:heatmap:",
  workDetailPrefix: "works:detail:",
  workTextPrefix: "works:text:",
  scheduleRunsPrefix: "schedules:runs:",
  topicMessagesPrefix: "topic:messages:",
  messageStepsPrefix: "topic:msg-steps:",
  topicRoutingPreviewPrefix: "topic:routing-preview:",
  legacyMigrationDetect: "migration:legacy-detect",
  hostRelayPolicy: "host:relay-policy",
  socialState: "social:state",
  socialCircles: "social:circles",
  socialPlazaPrefix: "social:plaza:",
}         ;

                                       
                                 
                               
 

