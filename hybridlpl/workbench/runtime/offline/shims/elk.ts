// elkjs stand-in: ELK lays out the configurator's views (feature graph, counterexamples, meta-model),
// which the offline product editor does not include
export default class ELK {
  layout(): Promise<never> {
    return Promise.reject(new Error("ELK layout is not part of the offline product editor"));
  }
}
