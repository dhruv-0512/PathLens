"""Schedulers see only candidate flows, the running posterior and their own RNG."""


def select(strategy, model, flows, index, rng):
    if strategy == "uniform":
        return flows[index % len(flows)]
    if strategy == "random":
        return rng.choice(flows)
    if strategy == "adaptive":
        posterior = model.posterior()
        return max(rng.sample(flows, len(flows)), key=lambda f: model.gain(f, posterior))
    raise ValueError(f"Unknown schedule {strategy}")
