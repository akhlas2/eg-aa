import { useQuery } from '@tanstack/react-query';
import { api } from '../api';

export function MeterPointsPage() {
  const { data, isPending, isError, error } = useQuery({
    queryKey: ['meter-points'],
    queryFn: api.meterPoints,
  });

  return (
    <>
      <h1>Metering points</h1>
      {isPending && <p>Loading…</p>}
      {isError && <p className="error">Could not load metering points: {error.message}</p>}
      {data && data.length === 0 && (
        <p className="hint">
          No metering points yet. The importer (step 2) fills them from OctoMesh.
        </p>
      )}
      {data && data.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Type</th>
              <th>Status</th>
              <th>Registers</th>
            </tr>
          </thead>
          <tbody>
            {data.map((m) => (
              <tr key={m.id}>
                <td>{m.name}</td>
                <td>{m.type.toLowerCase()}</td>
                <td>{m.status.toLowerCase()}</td>
                <td>{m.registers.join(', ')}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
