// Pull requests execute the program from their trusted base revision.
import { workflow } from "runnerless/v1";

const program = workflow()
  .titlePolicy()
  .codexReview();

export function configure(): void { program.configure(); }
export function run(): void { program.run(); }
