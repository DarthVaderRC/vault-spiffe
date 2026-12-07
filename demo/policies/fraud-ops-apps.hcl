# One policy for every fraud-ops workload. The path is filled in from the
# caller's entity name, so each workload reads only its own secrets.
path "kv/data/apps/{{identity.entity.name}}/*" {
  capabilities = ["read"]
}
