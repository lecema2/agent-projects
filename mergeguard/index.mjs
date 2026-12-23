import { defineTool } from '@deepseek-ai/dsh-tools';
import { registerTools } from './adapter.mjs';
export const name='mergeguard';
export const inject=['tools'];
export function apply(ctx){registerTools(ctx,defineTool)}
